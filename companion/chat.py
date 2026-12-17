"""Conversation + message management and the main chat endpoint."""
import logging

from flask import Blueprint, current_app, jsonify, request, session
from sqlalchemy import desc, select

from .extensions import get_session
from .models import Conversation, Message, utcnow
from .safety import assess_risk
from .security import cipher, current_uid, limiter, login_required

log = logging.getLogger(__name__)
bp = Blueprint("chat", __name__, url_prefix="/api")

MAX_MESSAGE_CHARS = 2000


def _title_from(text: str) -> str:
    t = " ".join(text.split())
    return (t[:45] + "…") if len(t) > 46 else (t or "New conversation")


def _msg_dict(m: Message) -> dict:
    return {"id": m.id, "role": m.role, "content": cipher().decrypt(m.content_enc), "via_voice": m.via_voice,
            "crisis": m.flagged_crisis, "source": m.source, "created_at": m.created_at.isoformat() + "Z"}


def _owned_conversation(conv_id) -> Conversation | None:
    """Row-level authorisation: a user can only touch their own conversations."""
    try:
        conv_id = int(conv_id)
    except (TypeError, ValueError):
        return None
    conv = get_session().get(Conversation, conv_id)
    return conv if conv and conv.user_id == session.get("uid") else None


def _history(conv: Conversation) -> list:
    return [{"role": m.role, "content": cipher().decrypt(m.content_enc)} for m in conv.messages]


@bp.get("/conversations")
@login_required
def list_conversations():
    limit = min(int(request.args.get("limit", 50) or 50), 100)
    rows = get_session().scalars(
        select(Conversation).where(Conversation.user_id == current_uid()).order_by(desc(Conversation.updated_at)).limit(limit)
    ).all()
    return jsonify(conversations=[{"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat() + "Z"} for c in rows])


@bp.post("/conversations")
@login_required
def create_conversation():
    conv = Conversation(user_id=current_uid())
    db = get_session()
    db.add(conv)
    db.commit()
    return jsonify(id=conv.id, title=conv.title), 201


@bp.get("/conversations/<int:conv_id>")
@login_required
def get_conversation(conv_id):
    conv = _owned_conversation(conv_id)
    if not conv:
        return jsonify(error="Conversation not found."), 404
    return jsonify(id=conv.id, title=conv.title, messages=[_msg_dict(m) for m in conv.messages])


@bp.delete("/conversations/<int:conv_id>")
@login_required
def delete_conversation(conv_id):
    conv = _owned_conversation(conv_id)
    if not conv:
        return jsonify(error="Conversation not found."), 404
    db = get_session()
    db.delete(conv)
    db.commit()
    return jsonify(ok=True)


@bp.post("/conversations/<int:conv_id>/clear")
@login_required
def clear_conversation(conv_id):
    conv = _owned_conversation(conv_id)
    if not conv:
        return jsonify(error="Conversation not found."), 404
    db = get_session()
    for m in list(conv.messages):
        db.delete(m)
    conv.title = "New conversation"
    db.commit()
    return jsonify(ok=True)


@bp.delete("/conversations")
@login_required
def delete_all_conversations():
    db = get_session()
    for c in db.scalars(select(Conversation).where(Conversation.user_id == current_uid())).all():
        db.delete(c)
    db.commit()
    return jsonify(ok=True)


def _respond(conv: Conversation, voice: bool):
    """Generate + persist the assistant reply for the conversation's current history."""
    ai = current_app.extensions["ai"]
    result = ai.reply(_history(conv), voice=voice)
    db = get_session()
    msg = Message(conversation_id=conv.id, role="assistant", content_enc=cipher().encrypt(result["text"]),
                  source=result["source"], flagged_crisis=result["risk"] == "crisis")
    db.add(msg)
    conv.updated_at = utcnow()
    db.commit()
    return msg, result


@bp.post("/chat")
@login_required
def chat():
    uid = current_uid()
    if not limiter.allow(f"chat:{uid}", current_app.config["CHAT_RATE_LIMIT"]):
        return jsonify(error="You're sending messages quickly. Please wait a few seconds."), 429
    d = request.get_json(silent=True) or {}
    text = str(d.get("message", "")).strip()
    voice = bool(d.get("voice", False))
    if not text:
        return jsonify(error="Please type a message."), 400
    if len(text) > MAX_MESSAGE_CHARS:
        return jsonify(error=f"Message is too long (max {MAX_MESSAGE_CHARS} characters)."), 400

    db = get_session()
    conv = _owned_conversation(d.get("conversation_id")) if d.get("conversation_id") else None
    if d.get("conversation_id") and not conv:
        return jsonify(error="Conversation not found."), 404
    if conv is None:
        conv = Conversation(user_id=uid, title=_title_from(text))
        db.add(conv)
        db.flush()
    elif not conv.messages:
        conv.title = _title_from(text)

    risk = assess_risk(text)
    umsg = Message(conversation_id=conv.id, role="user", content_enc=cipher().encrypt(text),
                   via_voice=voice, flagged_crisis=risk.level == "crisis")
    db.add(umsg)
    db.commit()
    db.refresh(conv)
    try:
        amsg, result = _respond(conv, voice)
    except Exception:  # noqa: BLE001
        log.exception("chat failed")
        db.rollback()
        return jsonify(error="Something went wrong on our side. Please try again."), 500
    return jsonify(conversation_id=conv.id, title=conv.title, user_message=_msg_dict(umsg),
                   assistant_message=_msg_dict(amsg), risk=result["risk"], source=result["source"])


@bp.post("/chat/regenerate")
@login_required
def regenerate():
    uid = current_uid()
    if not limiter.allow(f"chat:{uid}", current_app.config["CHAT_RATE_LIMIT"]):
        return jsonify(error="Please wait a few seconds before trying again."), 429
    d = request.get_json(silent=True) or {}
    conv = _owned_conversation(d.get("conversation_id"))
    if not conv:
        return jsonify(error="Conversation not found."), 404
    db = get_session()
    msgs = list(conv.messages)
    if msgs and msgs[-1].role == "assistant":
        db.delete(msgs[-1])
        db.commit()
        db.refresh(conv)
    if not conv.messages or conv.messages[-1].role != "user":
        return jsonify(error="Nothing to regenerate."), 400
    try:
        amsg, result = _respond(conv, bool(d.get("voice", False)))
    except Exception:  # noqa: BLE001
        log.exception("regenerate failed")
        db.rollback()
        return jsonify(error="Something went wrong on our side. Please try again."), 500
    return jsonify(conversation_id=conv.id, assistant_message=_msg_dict(amsg), risk=result["risk"], source=result["source"])
