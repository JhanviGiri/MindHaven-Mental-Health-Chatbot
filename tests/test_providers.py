import pytest
import requests

from companion.ai import providers
from companion.ai.fallback import fallback_reply


class R:
    def __init__(self, status, payload=None, text=""):
        self.status_code, self._p, self.text = status, payload, text

    def json(self):
        return self._p


def mk(cls, **kw):
    return cls(cls.__name__, "key", "m", timeout=2, max_retries=2, **kw)


@pytest.fixture(autouse=True)
def nosleep(monkeypatch):
    monkeypatch.setattr(providers.time, "sleep", lambda s: None)


def test_gemini_parsing_and_request_shape(monkeypatch):
    seen = {}
    def post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, json=json)
        return R(200, {"candidates": [{"content": {"parts": [{"text": "Hello "}, {"text": "there"}]}}]})
    monkeypatch.setattr(providers.requests, "post", post)
    out = mk(providers.GeminiProvider).generate("sys", [{"role": "assistant", "content": "x"}, {"role": "user", "content": "hi"}])
    assert out == "Hello there"
    assert "key" not in seen["url"]  # API key goes in a header, never the URL
    assert seen["json"]["contents"][0]["role"] == "user"  # leading assistant turn stripped
    assert seen["json"]["systemInstruction"]["parts"][0]["text"] == "sys"


@pytest.mark.parametrize("cls", [providers.OpenAIProvider, providers.GroqProvider])
def test_openai_compat_parsing(monkeypatch, cls):
    monkeypatch.setattr(providers.requests, "post", lambda *a, **k: R(200, {"choices": [{"message": {"content": " hi "}}]}))
    assert mk(cls).generate("s", [{"role": "user", "content": "x"}]) == "hi"


def test_retry_on_429_then_success(monkeypatch):
    calls = {"n": 0}
    def post(*a, **k):
        calls["n"] += 1
        return R(429) if calls["n"] < 3 else R(200, {"choices": [{"message": {"content": "ok"}}]})
    monkeypatch.setattr(providers.requests, "post", post)
    assert mk(providers.OpenAIProvider).generate("s", [{"role": "user", "content": "x"}]) == "ok" and calls["n"] == 3


def test_auth_error_not_retried(monkeypatch):
    calls = {"n": 0}
    def post(*a, **k):
        calls["n"] += 1
        return R(401, text="secret body")
    monkeypatch.setattr(providers.requests, "post", post)
    with pytest.raises(providers.ProviderError) as e:
        mk(providers.GroqProvider).generate("s", [{"role": "user", "content": "x"}])
    assert calls["n"] == 1 and "secret body" not in str(e.value)


def test_timeout_exhausts_retries(monkeypatch):
    def post(*a, **k):
        raise requests.Timeout()
    monkeypatch.setattr(providers.requests, "post", post)
    with pytest.raises(providers.ProviderError):
        mk(providers.OpenAIProvider).generate("s", [{"role": "user", "content": "x"}])


def test_missing_key():
    with pytest.raises(providers.ProviderNotConfigured):
        providers.GeminiProvider("gemini", "", "m").generate("s", [{"role": "user", "content": "x"}])


def test_secondary_provider_used_only_on_primary_failure(app, user, monkeypatch):
    from companion.ai.service import AIService
    class Cfg:
        def __getattr__(self, n): return app.config[n]
    cfg = Cfg()
    app.config.update(AI_PROVIDER="gemini", AI_FALLBACK_PROVIDER="groq", GEMINI_API_KEY="a", GROQ_API_KEY="b")
    app.extensions["ai"] = AIService(cfg)
    order = []
    def gen(self, s, m, max_tokens=None):
        order.append(self.name)
        if self.name == "gemini":
            raise providers.ProviderError("down", retryable=True)
        return "from groq"
    monkeypatch.setattr(providers.BaseProvider, "generate", gen)
    j = user.post("/api/chat", message="hello").get_json()
    assert order == ["gemini", "groq"] and j["source"] == "groq"


def test_fallback_rules():
    assert "breathe" in fallback_reply("I feel so anxious", "").lower()
    assert fallback_reply("zzzz qqqq", "")
