"""Central configuration. All secrets come from environment variables."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    ENV = os.getenv("FLASK_ENV", "production").lower()
    DEBUG = ENV == "development"
    IS_PROD = ENV == "production"

    SECRET_KEY = os.getenv("SECRET_KEY", "")
    DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'companion.db'}")
    MESSAGE_ENCRYPTION_KEY = os.getenv("MESSAGE_ENCRYPTION_KEY", "")

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_PROD
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # audio uploads for cloud STT

    AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
    AI_FALLBACK_PROVIDER = os.getenv("AI_FALLBACK_PROVIDER", "").lower()
    AI_TIMEOUT = _int("AI_TIMEOUT_SECONDS", 25)
    AI_MAX_RETRIES = _int("AI_MAX_RETRIES", 2)
    AI_MAX_OUTPUT_TOKENS = _int("AI_MAX_OUTPUT_TOKENS", 500)
    AI_CONTEXT_MESSAGES = _int("AI_CONTEXT_MESSAGES", 20)

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    TTS_PROVIDER = os.getenv("TTS_PROVIDER", "none").lower()
    OPENAI_TTS_MODEL = os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
    OPENAI_TTS_VOICE = os.getenv("OPENAI_TTS_VOICE", "nova")
    STT_PROVIDER = os.getenv("STT_PROVIDER", "none").lower()
    GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo")
    OPENAI_STT_MODEL = os.getenv("OPENAI_STT_MODEL", "gpt-4o-mini-transcribe")

    FALLBACK_MODEL_PATH = os.getenv("FALLBACK_MODEL_PATH", str(BASE_DIR / "ml" / "chatbot_response_model.pkl"))

    CHAT_RATE_LIMIT = _int("CHAT_RATE_LIMIT_PER_MINUTE", 20)
    LOGIN_RATE_LIMIT = _int("LOGIN_RATE_LIMIT_PER_MINUTE", 8)
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
