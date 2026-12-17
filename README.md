# 🌿 MindHaven: AI Mental Health Companion

A calm, modern AI wellness companion with **text chat**, a **phone-call-style voice conversation mode** (with interruption), mood tracking, guided meditation and built-in safety guardrails. It runs on **cloud AI APIs** (Gemini / Groq / OpenAI), so there is **no local LLM, no Ollama, no GPU**. It runs on an ordinary laptop.

> ⚠️ **Not a medical product.** MindHaven is a supportive wellness companion, not a licensed therapist. It does not diagnose, treat, or prescribe, and it is not a crisis service.

This is an upgrade of the original Streamlit + Ollama/Mistral + MySQL college project (kept for reference in [`legacy/`](legacy/)).

## Screenshots
Add your own screenshots to `docs/screenshots/` and link them here:

| Dashboard | Chat | Voice call |
|---|---|---|
| `docs/screenshots/dashboard.png` | `docs/screenshots/chat.png` | `docs/screenshots/voice.png` |

## Features
| Area | What you get |
|---|---|
| **Chat** | Bubble UI, typing indicator, auto-scroll, conversation history, clear chat, copy, regenerate, read-aloud, per-conversation context memory |
| **Voice input** | Dictate into the composer (edit before sending), mic-permission handling, recording indicator, clear errors |
| **Voice output** | Browser voices by default, optional natural cloud TTS; mute, voice selection, pause / resume / stop |
| **Voice call mode** | Hands-free loop: listen → think → speak → listen. Listening / thinking / speaking indicators, mic status, mic-mute, voice-mute, live transcript, end-call, **barge-in (interrupt the AI by speaking)** |
| **Wellness** | Daily mood check-in, mood history + analytics (averages, streak, trend, distribution), mood-based activities, affirmations (curated or AI-written), breathing exercise, guided meditations (voice optional) |
| **Safety** | Crisis-intent detection with deterministic emergency guidance (no LLM involved), output validator (blocks diagnoses/medication advice), strict system prompt, always-visible "Need help now?" |
| **Security** | bcrypt passwords (legacy SHA-256 hashes auto-upgrade on login), signed sessions, CSRF protection, login/chat rate limits, **chat messages & mood notes encrypted at rest** (Fernet), per-user row-level access, security headers + CSP, account deletion |
| **AI layer** | Switch Gemini ↔ Groq ↔ OpenAI via one env var, timeouts, retries with backoff, rate-limit handling, optional secondary provider (used **only** if the first fails), offline ML/rule fallback |

## ⚡ Honest note on "real-time" voice
The voice call is a **turn-based pipeline with barge-in**:

`Speech-to-text (Web Speech API / Whisper) → cloud LLM → text-to-speech`

It *feels* like a phone call (continuous, hands-free, interruptible), but it is **not native speech-to-speech streaming audio** (like OpenAI Realtime or Gemini Live), so there is a short pause (~1-3 s) while the AI thinks. That trade-off was chosen deliberately for reliability, cost, browser support and easy deployment. See [Future improvements](#future-improvements) for the upgrade path.

**Browser support**

| Browser | Speech recognition | Voice call |
|---|---|---|
| Chrome / Edge (desktop & Android) | ✅ Web Speech API | ✅ |
| Safari (macOS/iOS) | ✅ Web Speech API (webkit) | ✅ |
| Firefox | ❌ Web Speech API → uses cloud STT if `STT_PROVIDER` is set | ✅ with `STT_PROVIDER=groq/openai` |

Microphone access requires **HTTPS** (or `localhost`). Use **headphones** during calls so the mic doesn't hear the assistant. An echo-guard is included, but speakers can still cause false interruptions. Chrome's Web Speech sends audio to Google's servers (a browser-level behaviour).

## Architecture
```
Browser (vanilla JS SPA, no build step)
 ├─ core.js   API client, safe markdown, mood chart (SVG)
 ├─ voice.js  Speaker (TTS) · WebSpeechEar / VadEar (STT) · VoiceCall state machine
 └─ app.js    router, dashboard, chat, mood, wellness, voice overlay
        │  JSON over HTTPS (session cookie + CSRF header)
Flask backend (companion/)
 ├─ auth.py       register/login/logout/delete, bcrypt, legacy hash upgrade
 ├─ chat.py       conversations, messages, regenerate, clear
 ├─ ai/           providers.py (Gemini/Groq/OpenAI) · service.py (orchestration) · prompts.py · fallback.py
 ├─ safety.py     crisis detection · output validation · helplines
 ├─ voice.py      optional cloud TTS (/api/voice/tts) and STT (/api/voice/stt)
 ├─ mood.py       check-ins + analytics        wellness.py  affirmations / meditations / activities
 ├─ security.py   Fernet encryption · CSRF · rate limiter · auth decorator
 └─ models.py     User ─< Conversation ─< Message ;  User ─< MoodEntry   (SQLAlchemy 2)
Database: SQLite (default) · MySQL · PostgreSQL via DATABASE_URL
```

**Message flow:** `user text → crisis check → (crisis? fixed emergency reply) else → LLM (last N messages as context) → output validator → store encrypted → UI (+ TTS)`.
API keys exist **only on the server**; the frontend never sees them.

### Why Flask instead of Streamlit?
Streamlit reruns the script on every interaction and can't hold a continuous microphone session, receive speech events, or do barge-in. A real-time voice UI needs a persistent browser client, so the frontend moved to vanilla JS served by Flask. The existing logic (auth, chat, affirmations, meditation, ML fallback) was ported, not discarded.

### Why SQLite by default?
So the project runs with zero setup on a laptop. MySQL (your original database) is fully supported. Just change `DATABASE_URL`.

## Quick start (local)
Requires Python 3.10+.

```bash
git clone <your-repo-url> && cd mindhaven
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                    # Windows: copy .env.example .env
```
Edit `.env`:
1. Get a **free** key: Gemini → <https://aistudio.google.com/apikey> · Groq → <https://console.groq.com/keys> · OpenAI → <https://platform.openai.com/api-keys>
2. Set `AI_PROVIDER=gemini` (or `groq` / `openai`) and the matching `*_API_KEY`.
3. Generate secrets:
   ```bash
   python -c "import secrets;print(secrets.token_hex(32))"                          # → SECRET_KEY
   python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"  # → MESSAGE_ENCRYPTION_KEY
   ```
4. Run:
   ```bash
   python init_db.py      # optional; tables are also auto-created on start
   FLASK_ENV=development python wsgi.py       # Windows PowerShell: $env:FLASK_ENV="development"; python wsgi.py
   ```
   Open <http://localhost:5000>. Create an account and start talking. 🎙️

Without any API key the app still works using the offline fallback (rules, or the ML model if trained), and shows "offline reply" under such messages.

### Choosing / switching AI provider
| Provider | Env vars | Notes |
|---|---|---|
| Gemini (default) | `GEMINI_API_KEY`, `GEMINI_MODEL` | Generous free tier |
| Groq | `GROQ_API_KEY`, `GROQ_MODEL` | Very fast (good for voice) |
| OpenAI | `OPENAI_API_KEY`, `OPENAI_MODEL` | Also enables cloud TTS / Whisper |

Set `AI_PROVIDER=groq` and restart. No code changes. `AI_FALLBACK_PROVIDER` is optional; it's called **only when the primary fails**, never in parallel, so you don't pay twice per message.

### Better voice (optional)
```env
TTS_PROVIDER=openai          # natural AI voice (needs OPENAI_API_KEY)
STT_PROVIDER=groq            # Whisper for Firefox / browsers without Web Speech (needs GROQ_API_KEY)
```
If cloud TTS fails the browser falls back to built-in voices automatically.

### Database setup
* **SQLite** (default): nothing to do. File is created at `instance/companion.db`.
* **MySQL**: `pip install PyMySQL`, create the DB (`CREATE DATABASE mental_health_chatbot CHARACTER SET utf8mb4;`), then `DATABASE_URL=mysql+pymysql://USER:PASSWORD@localhost:3306/mental_health_chatbot` and run `python init_db.py`.
* **PostgreSQL**: `pip install psycopg2-binary`, `DATABASE_URL=postgresql+psycopg2://USER:PASS@HOST:5432/DB`.
* **Existing users from the old app:** `LEGACY_DATABASE_URL=... python scripts/migrate_legacy_users.py`. Their old SHA-256 hashes are upgraded to bcrypt on first login.

### Optional: train the ML fallback
```bash
python ml/train_model.py                                   # uses data/responses_seed.csv
python ml/train_model.py --data path/to/extended_responses.xlsx   # your original dataset
```
The model is saved to `ml/chatbot_response_model.pkl` and used **only** if all cloud providers fail (and only above a confidence threshold).

### Tests
```bash
pip install -r requirements-dev.txt && pytest -q
```

## Deployment
Any host that runs Python (or Docker) works. **HTTPS is provided automatically** by Render / Railway / Fly.io / Heroku, which is required for the microphone.

**Render (easiest):** push to GitHub → *New → Blueprint* → select repo (`render.yaml` is included) → fill in `GEMINI_API_KEY` (or other provider key) and `MESSAGE_ENCRYPTION_KEY` → deploy.
**Heroku/Railway:** uses the included `Procfile`. **Docker:** `docker build -t mindhaven . && docker run -p 5000:5000 --env-file .env mindhaven`.

Production checklist:
- `FLASK_ENV=production` (secure cookies, requires `SECRET_KEY`)
- `MESSAGE_ENCRYPTION_KEY` set and **backed up** (without it stored messages can't be decrypted)
- Use a **managed Postgres/MySQL** `DATABASE_URL` (free-tier disks are ephemeral; SQLite would be wiped)
- Keys are set as server env vars, never in the repo
- Rate limiting is in-memory per process; for multiple instances use Redis (e.g. Flask-Limiter)

## Safety design
1. **Crisis detection:** regex on explicit suicidal / self-harm / violence intent (English + a few transliterated Hindi phrases). A match **skips the LLM** and returns a fixed, human-written message with emergency numbers (India Tele-MANAS 14416, 112; US 988; UK Samaritans 116 123) and a safe-check-in question. The voice call speaks a shorter spoken version.
2. **Distress signals** (hopeless, worthless…) add extra care instructions to the system prompt.
3. **System prompt** forbids diagnosis, medication advice, self-harm methods, and impersonating clinicians.
4. **Output validator** checks every model reply (diagnoses, medication names/dosages, harm methods, "I am a therapist") before it is stored, shown or spoken, and replaces unsafe output with a safe redirect.
5. **Privacy:** messages and mood notes encrypted at rest, logs never contain message text, API errors never reach the user, delete-account wipes everything.

Limitations: keyword detection can miss indirect expressions and can over-trigger; it is a safety net, not clinical screening. A production system should add human review, a stronger classifier and local helpline data. **Review the helpline numbers for your region.**

## Project structure
```
├── wsgi.py · config.py · init_db.py · requirements*.txt
├── .env.example · .gitignore · Procfile · Dockerfile · render.yaml
├── companion/            Flask app (modules above) + templates/ + static/
├── ml/train_model.py     fixed version of the original model.py
├── data/responses_seed.csv
├── scripts/migrate_legacy_users.py
├── tests/                36 tests (auth, safety, chat, providers, mood…)
└── legacy/               original Streamlit/Ollama prototype (secrets redacted)
```

## Future improvements
- **True speech-to-speech:** OpenAI Realtime API or Gemini Live over WebRTC/WebSocket for sub-second latency and native interruption.
- Streaming LLM responses with sentence-level TTS to cut perceived latency.
- Redis-backed rate limiting, email verification & password reset, optional 2FA.
- Journaling, CBT-style thought-record exercises, reminders / notifications, PWA install.
- Multi-language UI, ML-based risk classifier, therapist hand-off / consent-based sharing.

## Security note about the original code
The original `db.py` contained a hard-coded MySQL root password. **If it was ever committed to a public repo, change that password now** (and consider the git history compromised; rotate rather than just delete).

## License
MIT: add a `LICENSE` file before publishing.
