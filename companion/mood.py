"""Mood check-ins, history and basic (non-clinical) analytics."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from .extensions import get_session
from .models import MoodEntry
from .security import cipher, current_uid, login_required

bp = Blueprint("mood", __name__, url_prefix="/api/mood")

MOODS = {1: "Very low", 2: "Low", 3: "Okay", 4: "Good", 5: "Great"}
VALID_LABELS = {"calm", "happy", "grateful", "energetic", "okay", "tired", "anxious", "stressed", "sad", "angry", "lonely", "overwhelmed"}


def _parse_day(raw) -> date:
    today = datetime.now(timezone.utc).date()
    if not raw:
        return today
    try:
        d = date.fromisoformat(str(raw))
    except ValueError:
        return today
    # accept client-local dates (timezone differences) but never far past/future
    return d if abs((d - today).days) <= 1 else today


def _entry_dict(e: MoodEntry, with_note=True) -> dict:
    out = {"id": e.id, "date": e.day.isoformat(), "score": e.score, "label": e.label, "score_name": MOODS.get(e.score, "")}
    if with_note:
        out["note"] = cipher().decrypt(e.note_enc) if e.note_enc else ""
    return out


@bp.post("")
@login_required
def log_mood():
    d = request.get_json(silent=True) or {}
    try:
        score = int(d.get("score"))
    except (TypeError, ValueError):
        return jsonify(error="Please choose a mood."), 400
    if score not in MOODS:
        return jsonify(error="Mood must be between 1 and 5."), 400
    label = str(d.get("label", "")).lower().strip()
    label = label if label in VALID_LABELS else ""
    note = str(d.get("note", "")).strip()[:500]
    day = _parse_day(d.get("date"))
    db = get_session()
    entry = db.scalar(select(MoodEntry).where(MoodEntry.user_id == current_uid(), MoodEntry.day == day))
    if entry is None:
        entry = MoodEntry(user_id=current_uid(), day=day, score=score)
        db.add(entry)
    entry.score, entry.label = score, label
    entry.note_enc = cipher().encrypt(note) if note else ""
    db.commit()
    return jsonify(entry=_entry_dict(entry)), 201


@bp.get("")
@login_required
def history():
    days = max(1, min(int(request.args.get("days", 30) or 30), 365))
    since = datetime.now(timezone.utc).date() - timedelta(days=days - 1)
    rows = get_session().scalars(
        select(MoodEntry).where(MoodEntry.user_id == current_uid(), MoodEntry.day >= since).order_by(MoodEntry.day)
    ).all()
    return jsonify(entries=[_entry_dict(e) for e in rows])


@bp.get("/today")
@login_required
def today():
    day = _parse_day(request.args.get("date"))
    e = get_session().scalar(select(MoodEntry).where(MoodEntry.user_id == current_uid(), MoodEntry.day == day))
    return jsonify(entry=_entry_dict(e) if e else None)


@bp.get("/analytics")
@login_required
def analytics():
    today_ = datetime.now(timezone.utc).date()
    rows = get_session().scalars(
        select(MoodEntry).where(MoodEntry.user_id == current_uid(), MoodEntry.day >= today_ - timedelta(days=89)).order_by(MoodEntry.day)
    ).all()

    def avg(entries):
        return round(sum(e.score for e in entries) / len(entries), 2) if entries else None

    last7 = [e for e in rows if e.day > today_ - timedelta(days=7)]
    prev7 = [e for e in rows if today_ - timedelta(days=14) < e.day <= today_ - timedelta(days=7)]
    last30 = [e for e in rows if e.day > today_ - timedelta(days=30)]
    a7, p7 = avg(last7), avg(prev7)
    trend = None
    if a7 is not None and p7 is not None:
        trend = "up" if a7 - p7 >= 0.3 else "down" if p7 - a7 >= 0.3 else "steady"

    days_set = {e.day for e in rows}
    streak, d = 0, today_ if today_ in days_set else today_ - timedelta(days=1)
    while d in days_set:
        streak += 1
        d -= timedelta(days=1)

    labels = Counter(e.label for e in last30 if e.label)
    best = max(last30, key=lambda e: e.score, default=None)
    return jsonify(
        average_7d=a7, average_30d=avg(last30), previous_7d=p7, trend=trend, streak=streak, total_checkins=len(rows),
        distribution={str(k): sum(1 for e in last30 if e.score == k) for k in MOODS},
        top_feelings=[{"label": k, "count": v} for k, v in labels.most_common(3)],
        best_day=_entry_dict(best, False) if best else None,
        series=[_entry_dict(e, False) for e in last30],
    )
