"""Affirmations, guided meditations and mood-based wellness activities (non-clinical)."""
import random

from flask import Blueprint, current_app, jsonify, request

from .security import limiter, login_required, current_uid

bp = Blueprint("wellness", __name__, url_prefix="/api/wellness")

AFFIRMATIONS = [
    "You are doing better than you think, and it's okay to move at your own pace.",
    "Your feelings are valid, and they will not last forever.",
    "You have gotten through hard days before, and you can take this one step at a time.",
    "It's enough to do what you can today. Rest is productive too.",
    "You deserve the same kindness you so easily give to others.",
    "Small steps still count as progress.",
    "You are allowed to take up space and ask for support.",
    "This moment is hard, but you don't have to face it alone.",
    "You are more than your worst day or your harshest thought.",
    "Breathe in calm, breathe out tension. You are safe in this breath.",
    "Your effort matters, even when no one sees it.",
    "You are worthy of rest, joy, and care.",
]

ACTIVITIES = {
    "calm": [("Savour it", "Notice what is helping you feel calm right now and note it down so you can return to it."), ("Gentle stretch", "A slow 3-minute stretch can keep that steady feeling going.")],
    "happy": [("Capture the moment", "Write down 3 things that made today good."), ("Share it", "Message someone you care about and share your good mood.")],
    "grateful": [("Gratitude note", "Write a short thank-you message to someone who helped you.")],
    "energetic": [("Use the spark", "Pick one task you've been postponing and spend 20 focused minutes on it."), ("Move", "A brisk walk or dance to a favourite song.")],
    "okay": [("Check in with your body", "Try a 2-minute body scan: notice your head, shoulders, hands and feet."), ("Tiny joy", "Do one small thing you enjoy, even for 10 minutes.")],
    "tired": [("Rest without guilt", "A 10-20 minute break away from screens, or a short nap if you can."), ("Hydrate and eat", "A glass of water and a light snack can help.")],
    "anxious": [("4-6 breathing", "Breathe in for 4 seconds, out for 6. Repeat for 2 minutes."), ("5-4-3-2-1 grounding", "Name 5 things you see, 4 you feel, 3 you hear, 2 you smell, 1 you taste.")],
    "stressed": [("Brain dump", "Write everything on your mind for 5 minutes, then circle just one thing to do next."), ("Box breathing", "Inhale 4, hold 4, exhale 4, hold 4. Repeat 4 times.")],
    "sad": [("Be gentle", "Wrap up in something warm and play music that comforts you."), ("Reach out", "Send a short message to someone you trust, even just 'thinking of you'.")],
    "angry": [("Move it out", "A brisk 5-minute walk or shaking out your arms can help the intensity pass."), ("Pause and write", "Write what happened without filtering. You don't have to send it.")],
    "lonely": [("Small connection", "Text a friend or family member, or step outside where there are other people."), ("Companion mode", "Chat here for a bit. Talking it out can help.")],
    "overwhelmed": [("One thing only", "Pick the smallest next step and do only that."), ("Breathe and drop shoulders", "Three slow breaths, relaxing your shoulders on each exhale.")],
}
BY_SCORE = {1: "sad", 2: "stressed", 3: "okay", 4: "happy", 5: "energetic"}

MEDITATIONS = [
    {"id": "breath", "title": "Three-minute breathing space", "minutes": 3, "theme": "breath", "steps": [
        "Find a comfortable position. Let your hands rest, and let your shoulders drop.",
        "Take a slow breath in through your nose... and a long breath out through your mouth.",
        "Again. Breathing in... feeling the air fill your belly... and breathing out, letting go.",
        "If your mind wanders, that's okay. Simply notice, and gently return to your breath.",
        "Keep breathing at your own pace... in... and out... for a few more breaths.",
        "Now notice your body sitting here. Notice the support beneath you.",
        "When you're ready, gently open your eyes. Carry this calm with you."]},
    {"id": "bodyscan", "title": "Five-minute body scan", "minutes": 5, "theme": "body", "steps": [
        "Settle in, and take three slow, deep breaths.",
        "Bring your attention to your feet. Notice any sensations... and let them soften.",
        "Move your attention up through your legs... letting them feel heavy and supported.",
        "Notice your belly and chest rising and falling... with no need to change anything.",
        "Soften your shoulders, your arms, your hands... letting go of tension with each exhale.",
        "Relax your jaw, your eyes, your forehead... and let your face be soft.",
        "Take one more deep breath, feeling your whole body at rest.",
        "Slowly bring movement back to your fingers and toes... and open your eyes when you're ready."]},
    {"id": "grounding", "title": "Quick grounding (5-4-3-2-1)", "minutes": 3, "theme": "grounding", "steps": [
        "Take a slow breath in... and out.",
        "Look around, and silently name five things you can see.",
        "Now notice four things you can feel: your feet on the floor, your clothes, the air on your skin.",
        "Listen for three sounds, near or far.",
        "Notice two things you can smell, or recall two smells you like.",
        "Notice one thing you can taste. Then take one more slow breath. You are here, and you are okay."]},
    {"id": "sleep", "title": "Wind-down for sleep", "minutes": 5, "theme": "sleep", "steps": [
        "Lie down comfortably, and let the day soften around you.",
        "Breathe in slowly for four... and out slowly for six...",
        "Imagine a warm, heavy feeling spreading from your head down to your toes.",
        "If thoughts arrive, let them drift by like clouds, with no need to follow them.",
        "With every exhale, sink a little deeper into your bed.",
        "You've done enough for today. It's safe to rest now."]},
]


@bp.get("/affirmation")
@login_required
def affirmation():
    mood = str(request.args.get("mood", "stressed"))[:30]
    if request.args.get("ai") == "1" and limiter.allow(f"aff:{current_uid()}", 6):
        text = current_app.extensions["ai"].affirmation(mood)
        if text:
            return jsonify(text=text, source="ai")
    return jsonify(text=random.choice(AFFIRMATIONS), source="curated")


@bp.get("/meditations")
@login_required
def meditations():
    return jsonify(meditations=MEDITATIONS)


@bp.post("/meditation/generate")
@login_required
def generate_meditation():
    if not limiter.allow(f"med:{current_uid()}", 4):
        return jsonify(error="Please wait a moment before generating another."), 429
    d = request.get_json(silent=True) or {}
    theme = str(d.get("theme", "calming the mind")).strip()[:60] or "calming the mind"
    minutes = d.get("minutes") if d.get("minutes") in (2, 3, 5) else 3
    text = current_app.extensions["ai"].meditation(theme, minutes)
    if not text:
        return jsonify(error="Couldn't generate a custom meditation right now. Try one of the built-in ones."), 503
    steps = [s.strip() for s in text.replace("\r", "").split("\n\n") if s.strip()]
    return jsonify(meditation={"id": "custom", "title": f"Custom: {theme}", "minutes": minutes, "theme": theme, "steps": steps})


@bp.get("/activities")
@login_required
def activities():
    label = str(request.args.get("mood", "")).lower()
    if label not in ACTIVITIES:
        try:
            label = BY_SCORE[int(request.args.get("score", 3))]
        except (ValueError, KeyError):
            label = "okay"
    return jsonify(mood=label, activities=[{"title": t, "description": d} for t, d in ACTIVITIES[label]])
