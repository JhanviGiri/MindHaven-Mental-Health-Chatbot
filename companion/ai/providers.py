"""Cloud LLM providers (Gemini, Groq, OpenAI) over plain HTTPS - no heavy SDKs, nothing local.

All providers implement `generate(system, messages) -> str` where messages is a list of
{"role": "user"|"assistant", "content": str}. Errors are normalised into `ProviderError`.
"""
import logging
import time
from dataclasses import dataclass

import requests

log = logging.getLogger(__name__)


class ProviderError(Exception):
    """Raised when a provider cannot return a usable answer. `.user_hint` is safe to show users."""

    def __init__(self, message, *, retryable=False, rate_limited=False, status=None):
        super().__init__(message)
        self.retryable = retryable
        self.rate_limited = rate_limited
        self.status = status


class ProviderNotConfigured(ProviderError):
    pass


def _classify(status: int, body: str) -> ProviderError:
    # Never include the response body (it can echo request data); log truncated at debug only.
    log.debug("provider error body: %s", body[:300])
    if status == 429:
        return ProviderError("rate limited", retryable=True, rate_limited=True, status=status)
    if status in (500, 502, 503, 504):
        return ProviderError(f"server error {status}", retryable=True, status=status)
    if status in (401, 403):
        return ProviderError(f"authentication failed ({status}) - check the API key", status=status)
    if status == 400:
        return ProviderError("bad request (400)", status=status)
    return ProviderError(f"http {status}", status=status)


@dataclass
class BaseProvider:
    name: str
    api_key: str
    model: str
    timeout: int = 25
    max_retries: int = 2
    max_tokens: int = 500
    temperature: float = 0.8

    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, system: str, messages: list, max_tokens: int | None = None) -> str:
        if not self.configured():
            raise ProviderNotConfigured(f"{self.name} API key is not set")
        last = None
        for attempt in range(self.max_retries + 1):
            try:
                text = self._call(system, messages, max_tokens or self.max_tokens)
                if text and text.strip():
                    return text.strip()
                raise ProviderError("empty response", retryable=True)
            except requests.Timeout:
                last = ProviderError("timeout", retryable=True)
            except requests.ConnectionError:
                last = ProviderError("connection error", retryable=True)
            except ProviderError as e:
                last = e
                if not e.retryable:
                    break
            if attempt < self.max_retries:
                delay = min(4.0, 0.6 * (2 ** attempt)) + (0.4 if getattr(last, "rate_limited", False) else 0)
                log.warning("%s attempt %d failed (%s); retrying in %.1fs", self.name, attempt + 1, last, delay)
                time.sleep(delay)
        raise last

    def _call(self, system, messages, max_tokens) -> str:  # pragma: no cover - interface
        raise NotImplementedError


class OpenAICompatProvider(BaseProvider):
    """Used for both OpenAI and Groq (Groq exposes an OpenAI-compatible endpoint)."""
    url: str = ""

    def _call(self, system, messages, max_tokens):
        r = requests.post(
            self.url,
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json={
                "model": self.model,
                "messages": [{"role": "system", "content": system}, *messages],
                "temperature": self.temperature,
                "max_tokens": max_tokens,
            },
            timeout=self.timeout,
        )
        if r.status_code != 200:
            raise _classify(r.status_code, r.text)
        try:
            return r.json()["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError):
            raise ProviderError("malformed response", retryable=True)


class OpenAIProvider(OpenAICompatProvider):
    url = "https://api.openai.com/v1/chat/completions"


class GroqProvider(OpenAICompatProvider):
    url = "https://api.groq.com/openai/v1/chat/completions"


class GeminiProvider(BaseProvider):
    def _call(self, system, messages, max_tokens):
        contents = [
            {"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        # Gemini requires the conversation to start with a user turn and alternate sensibly.
        while contents and contents[0]["role"] != "user":
            contents.pop(0)
        if not contents:
            raise ProviderError("no user content")
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": contents,
                "generationConfig": {"temperature": self.temperature, "maxOutputTokens": max_tokens},
                "safetySettings": [
                    # We run our own safety layer; keep Google's filters at default-ish but don't hard-block
                    # distressed-but-harmless wellness talk.
                    {"category": c, "threshold": "BLOCK_ONLY_HIGH"}
                    for c in ("HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH",
                              "HARM_CATEGORY_SEXUALLY_EXPLICIT", "HARM_CATEGORY_DANGEROUS_CONTENT")
                ],
            },
            timeout=self.timeout,
        )
        if r.status_code != 200:
            raise _classify(r.status_code, r.text)
        try:
            data = r.json()
            cand = data["candidates"][0]
            parts = cand.get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts)
            if not text:
                raise ProviderError(f"blocked or empty ({cand.get('finishReason', 'unknown')})")
            return text
        except (KeyError, IndexError, ValueError):
            raise ProviderError("malformed or blocked response")


def build_provider(name: str, cfg) -> BaseProvider | None:
    common = dict(timeout=cfg.AI_TIMEOUT, max_retries=cfg.AI_MAX_RETRIES, max_tokens=cfg.AI_MAX_OUTPUT_TOKENS)
    if name == "gemini":
        return GeminiProvider("gemini", cfg.GEMINI_API_KEY, cfg.GEMINI_MODEL, **common)
    if name == "groq":
        return GroqProvider("groq", cfg.GROQ_API_KEY, cfg.GROQ_MODEL, **common)
    if name == "openai":
        return OpenAIProvider("openai", cfg.OPENAI_API_KEY, cfg.OPENAI_MODEL, **common)
    return None
