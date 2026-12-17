"""Authentication: bcrypt hashing, sessions, legacy SHA-256 upgrade, account deletion."""
import hashlib
import hmac
import logging
import re

import bcrypt
from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .extensions import get_session
from .models import User
from .security import client_ip, csrf_token, limiter, login_required

log = logging.getLogger(__name__)
bp = Blueprint("auth", __name__, url_prefix="/api/auth")

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
_DUMMY_HASH = bcrypt.hashpw(b"dummy-password", bcrypt.gensalt(rounds=12))


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def _is_bcrypt(h: str) -> bool:
    return h.startswith(("$2a$", "$2b$", "$2y$"))


def check_password(password: str, stored: str) -> tuple[bool, bool]:
    """Returns (valid, needs_rehash)."""
    pw = password.encode("utf-8")
    if _is_bcrypt(stored):
        try:
            return bcrypt.checkpw(pw, stored.encode("ascii")), False
        except ValueError:
            return False, False
    # Legacy unsalted SHA-256 (from the original prototype). Accept once, then upgrade.
    legacy = hashlib.sha256(pw).hexdigest()
    return hmac.compare_digest(legacy, stored), True


def _json():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _user_payload(u: User) -> dict:
    return {"id": u.id, "username": u.username, "display_name": u.display_name or u.username}


@bp.get("/me")
def me():
    uid = session.get("uid")
    user = get_session().get(User, uid) if uid else None
    if uid and not user:
        session.clear()
    return jsonify(user=_user_payload(user) if user else None, csrf=csrf_token())


@bp.post("/register")
def register():
    if not limiter.allow(f"reg:{client_ip()}", 10, 3600):
        return jsonify(error="Too many sign-up attempts. Please try later."), 429
    d = _json()
    username = str(d.get("username", "")).strip()
    password = str(d.get("password", ""))
    display = str(d.get("display_name", "")).strip()[:60]
    if not USERNAME_RE.match(username):
        return jsonify(error="Username must be 3-30 characters: letters, numbers, . _ -"), 400
    if len(password) < 8:
        return jsonify(error="Password must be at least 8 characters."), 400
    if len(password.encode("utf-8")) > 72:
        return jsonify(error="Password is too long (max 72 bytes)."), 400
    db = get_session()
    if db.scalar(select(User).where(func.lower(User.username) == username.lower())):
        return jsonify(error="That username is already taken."), 409
    user = User(username=username, password=hash_password(password), display_name=display)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return jsonify(error="That username is already taken."), 409
    session.clear()
    session.permanent = True
    session["uid"] = user.id
    return jsonify(user=_user_payload(user), csrf=csrf_token()), 201


@bp.post("/login")
def login():
    d = _json()
    username = str(d.get("username", "")).strip()
    password = str(d.get("password", ""))
    limit = current_app.config["LOGIN_RATE_LIMIT"]
    if not (limiter.allow(f"login-ip:{client_ip()}", limit * 3) and limiter.allow(f"login-u:{username.lower()}", limit)):
        return jsonify(error="Too many attempts. Please wait a minute and try again."), 429
    db = get_session()
    user = db.scalar(select(User).where(func.lower(User.username) == username.lower())) if username else None
    if user is None:
        bcrypt.checkpw(b"x", _DUMMY_HASH)  # equalise timing
        return jsonify(error="Incorrect username or password."), 401
    if len(password.encode("utf-8")) > 1024:
        return jsonify(error="Incorrect username or password."), 401
    ok, rehash = check_password(password, user.password)
    if not ok:
        return jsonify(error="Incorrect username or password."), 401
    if rehash:
        if len(password.encode("utf-8")) <= 72:
            user.password = hash_password(password)
            db.commit()
            log.info("Upgraded legacy password hash for user id=%s", user.id)
    session.clear()  # prevent session fixation
    session.permanent = True
    session["uid"] = user.id
    return jsonify(user=_user_payload(user), csrf=csrf_token())


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify(ok=True, csrf=csrf_token())


@bp.post("/delete-account")
@login_required
def delete_account():
    d = _json()
    db = get_session()
    user = db.get(User, session["uid"])
    ok, _ = check_password(str(d.get("password", "")), user.password)
    if not ok:
        return jsonify(error="Password is incorrect."), 403
    db.delete(user)  # cascades to conversations, messages, mood entries
    db.commit()
    session.clear()
    return jsonify(ok=True)
