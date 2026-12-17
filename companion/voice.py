"""Voice services.

Architecture (be precise about what this is):
  * Speech-to-text : browser Web Speech API (free, streaming interim results; Chrome/Edge/Safari).
                     Optional server-side cloud STT (Groq/OpenAI Whisper) for browsers without it (Firefox).
  * Text-to-speech : browser speechSynthesis by default; optional cloud TTS (OpenAI) for a more natural voice.
  * The voice call is a *turn-based pipeline* (STT -> LLM -> TTS) with barge-in. It is NOT native
    speech-to-speech streaming audio (e.g. OpenAI Realtime / Gemini Live).
"""
import logging
import re

import requests
from flask import Blueprint, Response, current_app, jsonify, request

from .security import current_uid, limiter, login_required

log = logging.getLogger(__name__)
bp = Blueprint("voice", __name__, url_prefix="/api/voice")

OPENAI_VOICES = ["nova", "shimmer", "alloy", "echo", "fable", "onyx", "sage", "coral"]
MAX_TTS_CHARS = 900
ALLOWED_AUDIO = {"audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav", "audio/x-wav", "audio/m4a", "audio/x-m4a"}


def cloud_tts_available(cfg) -> bool:
    return cfg["TTS_PROVIDER"] == "openai" and bool(cfg["OPENAI_API_KEY"])


def cloud_stt_available(cfg) -> bool:
    p = cfg["STT_PROVIDER"]
    return (p == "groq" and bool(cfg["GROQ_API_KEY"])) or (p == "openai" and bool(cfg["OPENAI_API_KEY"]))


def clean_for_speech(text: str) -> str:
    text = re.sub(r"[*_`#>~]+", "", text)
    text = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


@bp.get("/config")
@login_required
def voice_config():
    cfg = current_app.config
    return jsonify(
        cloud_tts=cloud_tts_available(cfg), cloud_stt=cloud_stt_available(cfg),
        voices=OPENAI_VOICES if cloud_tts_available(cfg) else [],
        default_voice=cfg["OPENAI_TTS_VOICE"],
        note="Voice calls are a turn-based pipeline (speech-to-text, AI, text-to-speech) with interruption support.",
    )


@bp.post("/tts")
@login_required
def tts():
    cfg = current_app.config
    if not cloud_tts_available(cfg):
        return jsonify(error="Cloud voice is not enabled; using the browser voice."), 501
    if not limiter.allow(f"tts:{current_uid()}", 40):
        return jsonify(error="Too many voice requests. Slow down a little."), 429
    d = request.get_json(silent=True) or {}
    text = clean_for_speech(str(d.get("text", "")))[:MAX_TTS_CHARS]
    voice = d.get("voice") if d.get("voice") in OPENAI_VOICES else cfg["OPENAI_TTS_VOICE"]
    if not text:
        return jsonify(error="No text to speak."), 400
    try:
        r = requests.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {cfg['OPENAI_API_KEY']}"},
            json={"model": cfg["OPENAI_TTS_MODEL"], "voice": voice, "input": text, "response_format": "mp3",
                  "instructions": "Speak in a warm, calm, gentle and supportive tone at a relaxed pace."},
            timeout=cfg["AI_TIMEOUT"],
        )
    except requests.RequestException as e:
        log.warning("TTS request failed: %s", type(e).__name__)
        return jsonify(error="Voice service unavailable; using the browser voice."), 502
    if r.status_code != 200:
        log.warning("TTS provider returned %s", r.status_code)
        return jsonify(error="Voice service unavailable; using the browser voice."), 502
    return Response(r.content, mimetype="audio/mpeg", headers={"Cache-Control": "no-store"})


@bp.post("/stt")
@login_required
def stt():
    cfg = current_app.config
    if not cloud_stt_available(cfg):
        return jsonify(error="Cloud speech recognition is not enabled."), 501
    if not limiter.allow(f"stt:{current_uid()}", 30):
        return jsonify(error="Too many requests. Slow down a little."), 429
    f = request.files.get("audio")
    if not f:
        return jsonify(error="No audio received."), 400
    mime = (f.mimetype or "").split(";")[0].lower()
    if mime not in ALLOWED_AUDIO:
        return jsonify(error="Unsupported audio format."), 415
    data = f.read()
    if len(data) < 800:
        return jsonify(text="")
    if cfg["STT_PROVIDER"] == "groq":
        url, key, model = "https://api.groq.com/openai/v1/audio/transcriptions", cfg["GROQ_API_KEY"], cfg["GROQ_STT_MODEL"]
    else:
        url, key, model = "https://api.openai.com/v1/audio/transcriptions", cfg["OPENAI_API_KEY"], cfg["OPENAI_STT_MODEL"]
    ext = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/mpeg": "mp3"}.get(mime, "wav")
    try:
        r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, data={"model": model},
                          files={"file": (f"speech.{ext}", data, mime)}, timeout=cfg["AI_TIMEOUT"])
    except requests.RequestException as e:
        log.warning("STT request failed: %s", type(e).__name__)
        return jsonify(error="Speech recognition is unavailable right now."), 502
    if r.status_code != 200:
        log.warning("STT provider returned %s", r.status_code)
        return jsonify(error="Speech recognition is unavailable right now."), 502
    try:
        return jsonify(text=str(r.json().get("text", "")).strip())
    except ValueError:
        return jsonify(error="Speech recognition returned an unexpected response."), 502
