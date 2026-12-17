"""Encryption at rest, CSRF, rate limiting, auth decorator."""
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from functools import wraps
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from flask import abort, current_app, jsonify, request, session


# ---------- message encryption ----------
class MessageCipher:
    def __init__(self, key: str, instance_dir: Path):
        if not key:
            keyfile = instance_dir / "dev_message.key"
            instance_dir.mkdir(parents=True, exist_ok=True)
            if keyfile.exists():
                key = keyfile.read_text().strip()
            else:
                key = Fernet.generate_key().decode()
                keyfile.write_text(key)
                try:
                    keyfile.chmod(0o600)
                except OSError:
                    pass
                current_app_logger = __import__("logging").getLogger(__name__)
                current_app_logger.warning(
                    "MESSAGE_ENCRYPTION_KEY not set - generated a local key file. Set the env var in production."
                )
        self._f = Fernet(key.encode() if isinstance(key, str) else key)

    def encrypt(self, text: str) -> str:
        return self._f.encrypt(text.encode("utf-8")).decode("ascii")

    def decrypt(self, token: str) -> str:
        try:
            return self._f.decrypt(token.encode("ascii")).decode("utf-8")
        except InvalidToken:
            return "[message could not be decrypted]"


def cipher() -> MessageCipher:
    return current_app.extensions["cipher"]


# ---------- rate limiting (in-memory sliding window; use Redis for multi-instance deploys) ----------
class RateLimiter:
    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: int = 60) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            if len(self._hits) > 10000:  # crude memory guard
                for k in [k for k, v in self._hits.items() if not v][:5000]:
                    self._hits.pop(k, None)
            return True


limiter = RateLimiter()


def client_ip() -> str:
    return request.remote_addr or "unknown"


# ---------- CSRF (double-submit via session token + header) ----------
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf_protect():
    """before_request hook for state-changing API calls."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
        sent = request.headers.get("X-CSRF-Token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            return jsonify(error="Session expired. Please refresh the page."), 403
    return None


# ---------- auth ----------
def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if not session.get("uid"):
            return jsonify(error="Please sign in."), 401
        return fn(*a, **kw)
    return wrapper


def current_uid() -> int:
    uid = session.get("uid")
    if not uid:
        abort(401)
    return uid
