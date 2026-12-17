"""Offline fallback used only when every cloud provider fails.

1. If a trained scikit-learn pipeline exists (see ml/train_model.py - this is the project's original ML
   model idea) and is confident, use its response.
2. Otherwise use a small rule-based set of supportive replies.
It is intentionally modest: it keeps the app usable during outages, nothing more.
"""
import logging
import os
import random
import re

log = logging.getLogger(__name__)

_RULES = [
    (r"\b(anxious|anxiety|nervous|worried|panic|overthink)", [
        "That sounds really uncomfortable. Let's slow down together: breathe in for 4, hold for 4, out for 6, and repeat a few times. What's weighing on your mind most right now?",
    ]),
    (r"\b(sad|down|cry|crying|lonely|empty|depressed)", [
        "I'm sorry you're feeling this way. Your feelings are valid, and you don't have to carry them alone. Would you like to tell me more about what's been happening?",
    ]),
    (r"\b(stress|stressed|overwhelm|pressure|exam|deadline)", [
        "That sounds like a lot. Sometimes writing everything down and picking just one small next step can lighten the load. What's one thing that feels doable today?",
    ]),
    (r"\b(sleep|insomnia|can'?t sleep|tired)", [
        "Poor sleep is exhausting. A quiet wind-down, dim lights and slow breathing can help some people. What does your evening usually look like?",
    ]),
    (r"\b(angry|anger|furious|frustrat)", [
        "It makes sense to feel frustrated. Taking a few slow breaths or a short walk can help the intensity settle. What happened?",
    ]),
    (r"\b(thank|thanks)", ["You're very welcome. I'm glad to be here with you."]),
    (r"\b(hi|hello|hey)\b", ["Hi, I'm glad you're here. How are you feeling today?"]),
]
_GENERIC = [
    "I'm here and I'm listening. Could you tell me a little more about how you're feeling?",
    "Thank you for sharing that with me. What feels most important for you right now?",
]

_model = None
_model_loaded = False


def _load(path: str):
    global _model, _model_loaded
    if _model_loaded:
        return _model
    _model_loaded = True
    if path and os.path.exists(path):
        try:
            import joblib
            _model = joblib.load(path)
            log.info("Loaded ML fallback model from %s", path)
        except Exception as e:  # noqa: BLE001 - optional component
            log.warning("Could not load ML fallback model: %s", e)
    return _model


def fallback_reply(user_text: str, model_path: str = "", min_confidence: float = 0.35) -> str:
    model = _load(model_path)
    if model is not None:
        try:
            if hasattr(model, "predict_proba"):
                probs = model.predict_proba([user_text])[0]
                best = int(probs.argmax())
                if probs[best] >= min_confidence:
                    return str(model.classes_[best])
            else:
                return str(model.predict([user_text])[0])
        except Exception as e:  # noqa: BLE001
            log.warning("ML fallback failed: %s", e)
    for pattern, replies in _RULES:
        if re.search(pattern, user_text, re.I):
            return random.choice(replies)
    return random.choice(_GENERIC)
