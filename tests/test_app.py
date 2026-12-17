import hashlib

import pytest

from companion.ai import providers
from companion.extensions import get_session
from companion.models import Message, User
from companion.safety import assess_risk, validate_output


# ---------- auth ----------
def test_register_login_logout(client):
    assert client.post("/api/auth/register", username="bob", password="short").status_code == 400
    assert client.post("/api/auth/register", username="b!", password="longenough1").status_code == 400
    assert client.post("/api/auth/register", username="bob", password="longenough1").status_code == 201
    assert client.post("/api/auth/register", username="BOB", password="longenough1").status_code == 409
    client.post("/api/auth/logout")
    assert client.get("/api/conversations").status_code == 401
    assert client.post("/api/auth/login", username="bob", password="wrong").status_code == 401
    assert client.post("/api/auth/login", username="bob", password="longenough1").status_code == 200
    assert client.get("/api/conversations").status_code == 200


def test_password_is_bcrypt(app, user):
    with app.app_context():
        u = get_session().query(User).filter_by(username="alice").one()
        assert u.password.startswith("$2")


def test_legacy_sha256_hash_upgrades(app, client):
    with app.app_context():
        db = get_session()
        db.add(User(username="old", password=hashlib.sha256(b"oldpassword").hexdigest()))
        db.commit()
    assert client.post("/api/auth/login", username="old", password="nope").status_code == 401
    assert client.post("/api/auth/login", username="old", password="oldpassword").status_code == 200
    with app.app_context():
        assert get_session().query(User).filter_by(username="old").one().password.startswith("$2")


def test_csrf_required(app, user):
    raw = app.test_client()
    assert raw.post("/api/auth/login", json={"username": "alice", "password": "s3cretpass"}).status_code == 403


# ---------- safety ----------
@pytest.mark.parametrize("text", ["I want to kill myself", "i want to die", "I've been thinking about suicide",
                                  "I'm going to end my life tonight", "I keep wanting to hurt myself", "i don't want to live anymore"])
def test_crisis_detected(text):
    assert assess_risk(text).level == "crisis"


@pytest.mark.parametrize("text", ["I'm stressed about exams", "this deadline is killing me", "I'm not suicidal, just tired", "great day today"])
def test_not_crisis(text):
    assert assess_risk(text).level != "crisis"


def test_validator():
    assert validate_output("That sounds hard. Want to try some slow breathing?").ok
    assert not validate_output("You have clinical depression.").ok
    assert not validate_output("You should take 50 mg of sertraline daily.").ok
    assert not validate_output("").ok


# ---------- chat ----------
def test_chat_fallback_and_persistence(app, user):
    r = user.post("/api/chat", message="I feel anxious about exams")
    assert r.status_code == 200
    j = r.get_json()
    assert j["source"] == "fallback" and j["assistant_message"]["content"]
    cid = j["conversation_id"]
    # stored encrypted
    with app.app_context():
        raw = get_session().query(Message).first().content_enc
        assert "anxious" not in raw
    conv = user.get(f"/api/conversations/{cid}").get_json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert "anxious" in conv["messages"][0]["content"]


def test_crisis_bypasses_llm(app, user, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("LLM must not be called for crisis messages")
    monkeypatch.setattr(providers.BaseProvider, "generate", boom)
    j = user.post("/api/chat", message="I want to kill myself").get_json()
    assert j["risk"] == "crisis" and j["source"] == "safety"
    assert "Tele-MANAS" in j["assistant_message"]["content"] and "988" in j["assistant_message"]["content"]


def test_llm_used_and_unsafe_output_replaced(app, user, monkeypatch):
    app.extensions["ai"].primary.api_key = "k"
    monkeypatch.setattr(providers.BaseProvider, "generate", lambda self, s, m, max_tokens=None: "I'm here with you. What happened today?")
    j = user.post("/api/chat", message="rough day").get_json()
    assert j["source"] == "gemini" and "here with you" in j["assistant_message"]["content"]
    monkeypatch.setattr(providers.BaseProvider, "generate", lambda self, s, m, max_tokens=None: "You have bipolar disorder. Take 20 mg of lithium.")
    j = user.post("/api/chat", message="why am I like this", conversation_id=j["conversation_id"]).get_json()
    assert j["source"] == "safety" and "lithium" not in j["assistant_message"]["content"]


def test_provider_failure_falls_back(app, user, monkeypatch):
    app.extensions["ai"].primary.api_key = "k"
    def fail(self, s, m, max_tokens=None):
        raise providers.ProviderError("rate limited", rate_limited=True)
    monkeypatch.setattr(providers.BaseProvider, "generate", fail)
    j = user.post("/api/chat", message="hello").get_json()
    assert j["source"] == "fallback"


def test_context_is_passed(app, user, monkeypatch):
    app.extensions["ai"].primary.api_key = "k"
    seen = {}
    def gen(self, s, m, max_tokens=None):
        seen["m"] = m
        return "Okay."
    monkeypatch.setattr(providers.BaseProvider, "generate", gen)
    j = user.post("/api/chat", message="my name is Asha").get_json()
    user.post("/api/chat", message="what's my name?", conversation_id=j["conversation_id"])
    assert [x["content"] for x in seen["m"]][:1] == ["my name is Asha"] and len(seen["m"]) == 3


def test_regenerate_clear_delete(user):
    j = user.post("/api/chat", message="hello there").get_json()
    cid = j["conversation_id"]
    r = user.post("/api/chat/regenerate", conversation_id=cid)
    assert r.status_code == 200
    assert len(user.get(f"/api/conversations/{cid}").get_json()["messages"]) == 2
    assert user.post(f"/api/conversations/{cid}/clear").status_code == 200
    assert user.get(f"/api/conversations/{cid}").get_json()["messages"] == []
    assert user.delete(f"/api/conversations/{cid}").status_code == 200
    assert user.get(f"/api/conversations/{cid}").status_code == 404


def test_conversations_are_private(app, user):
    cid = user.post("/api/chat", message="secret thing").get_json()["conversation_id"]
    from tests.conftest import Client
    other = Client(app)
    other.post("/api/auth/register", username="mallory", password="password123")
    assert other.get(f"/api/conversations/{cid}").status_code == 404
    assert other.delete(f"/api/conversations/{cid}").status_code == 404
    assert other.post("/api/chat", message="hi", conversation_id=cid).status_code == 404


def test_validation(user):
    assert user.post("/api/chat", message="  ").status_code == 400
    assert user.post("/api/chat", message="x" * 2001).status_code == 400


# ---------- mood / wellness / voice ----------
def test_mood_flow(user):
    assert user.post("/api/mood", score=9).status_code == 400
    assert user.post("/api/mood", score=2, label="anxious", note="tough").status_code == 201
    assert user.post("/api/mood", score=4, label="calm").status_code == 201  # same-day update
    h = user.get("/api/mood?days=7").get_json()["entries"]
    assert len(h) == 1 and h[0]["score"] == 4
    a = user.get("/api/mood/analytics").get_json()
    assert a["streak"] == 1 and a["average_7d"] == 4
    assert user.get("/api/wellness/activities?mood=anxious").get_json()["activities"]


def test_wellness(user):
    assert user.get("/api/wellness/affirmation").get_json()["text"]
    assert len(user.get("/api/wellness/meditations").get_json()["meditations"]) >= 3


def test_voice_endpoints_disabled_by_default(user):
    cfg = user.get("/api/voice/config").get_json()
    assert cfg["cloud_tts"] is False and cfg["cloud_stt"] is False
    assert user.post("/api/voice/tts", text="hi").status_code == 501


def test_delete_account(app, user):
    user.post("/api/chat", message="hello")
    assert user.post("/api/auth/delete-account", password="wrong").status_code == 403
    assert user.post("/api/auth/delete-account", password="s3cretpass").status_code == 200
    with app.app_context():
        assert get_session().query(Message).count() == 0
