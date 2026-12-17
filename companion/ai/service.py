"""AI orchestration: provider choice, context building, safety validation, fallback."""
import logging

from ..safety import SAFE_REPLACEMENT, assess_risk, crisis_response, crisis_response_voice, validate_output
from .fallback import fallback_reply
from .prompts import (AFFIRMATION_PROMPT, BASE_SYSTEM_PROMPT, ELEVATED_ADDENDUM, MEDITATION_PROMPT, VOICE_ADDENDUM)
from .providers import ProviderError, build_provider

log = logging.getLogger(__name__)

MAX_CONTEXT_CHARS = 12000


class AIService:
    def __init__(self, cfg):
        self.cfg = cfg
        self.primary = build_provider(cfg.AI_PROVIDER, cfg)
        self.secondary = build_provider(cfg.AI_FALLBACK_PROVIDER, cfg) if cfg.AI_FALLBACK_PROVIDER and cfg.AI_FALLBACK_PROVIDER != cfg.AI_PROVIDER else None
        if self.primary is None:
            log.error("Unknown AI_PROVIDER '%s' (use gemini, groq or openai)", cfg.AI_PROVIDER)
        elif not self.primary.configured():
            log.warning("AI provider '%s' has no API key - chat will use the offline fallback.", cfg.AI_PROVIDER)

    def status(self) -> dict:
        return {
            "provider": self.cfg.AI_PROVIDER,
            "configured": bool(self.primary and self.primary.configured()),
        }

    @staticmethod
    def _trim_context(history: list, max_messages: int) -> list:
        msgs = history[-max_messages:]
        total, out = 0, []
        for m in reversed(msgs):  # keep the most recent within a character budget
            total += len(m["content"])
            if total > MAX_CONTEXT_CHARS and out:
                break
            out.append(m)
        out.reverse()
        while out and out[0]["role"] != "user":
            out.pop(0)
        return out

    def _chain(self):
        return [p for p in (self.primary, self.secondary) if p is not None and p.configured()]

    def reply(self, history: list, *, voice: bool = False) -> dict:
        """history: ordered [{'role','content'}] ending with the user's latest message.
        Returns {'text', 'source', 'risk'}. Never raises."""
        last_user = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
        risk = assess_risk(last_user)

        # 1) Crisis: deterministic, human-written response. No LLM call (fast, free, predictable).
        if risk.level == "crisis":
            return {"text": crisis_response_voice() if voice else crisis_response(), "source": "safety", "risk": "crisis"}

        system = BASE_SYSTEM_PROMPT + (VOICE_ADDENDUM if voice else "") + (ELEVATED_ADDENDUM if risk.level == "elevated" else "")
        context = self._trim_context(history, self.cfg.AI_CONTEXT_MESSAGES)

        # 2) Cloud LLM (primary; secondary only if primary fails)
        for provider in self._chain():
            try:
                text = provider.generate(system, context)
            except ProviderError as e:
                log.warning("Provider %s failed: %s", provider.name, e)
                continue
            except Exception:  # noqa: BLE001
                log.exception("Unexpected error from provider %s", provider.name)
                continue
            check = validate_output(text)
            if not check.ok:
                log.warning("Output rejected by validator (%s) from %s", check.reason, provider.name)
                return {"text": SAFE_REPLACEMENT, "source": "safety", "risk": risk.level}
            return {"text": text, "source": provider.name, "risk": risk.level}

        # 3) Offline fallback (ML model or rules)
        text = fallback_reply(last_user, self.cfg.FALLBACK_MODEL_PATH)
        if not validate_output(text).ok:
            text = SAFE_REPLACEMENT
        return {"text": text, "source": "fallback", "risk": risk.level}

    # ---- single-shot helpers (affirmations / meditation) ----
    def _one_shot(self, prompt: str, max_tokens: int) -> str | None:
        for provider in self._chain():
            try:
                text = provider.generate(BASE_SYSTEM_PROMPT, [{"role": "user", "content": prompt}], max_tokens=max_tokens)
                if validate_output(text).ok:
                    return text.strip().strip('"')
            except Exception as e:  # noqa: BLE001
                log.warning("one-shot via %s failed: %s", provider.name, e)
        return None

    def affirmation(self, mood: str = "stressed") -> str | None:
        return self._one_shot(AFFIRMATION_PROMPT.format(mood=mood[:30]), 80)

    def meditation(self, theme: str = "calming the mind", minutes: int = 3) -> str | None:
        return self._one_shot(MEDITATION_PROMPT.format(theme=theme[:60], minutes=minutes), 700)
