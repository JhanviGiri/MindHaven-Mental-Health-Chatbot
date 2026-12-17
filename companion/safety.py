"""Mental-health safety layer: crisis detection, emergency guidance, output validation.

This is a rule-based first line of defence (fast, free, deterministic, works offline). It is
intentionally conservative: false positives show a gentle check-in; false negatives are the
risk we minimise. It does NOT replace human crisis services.
"""
import re
from dataclasses import dataclass

DISCLAIMER = (
    "MindHaven is a supportive wellness companion, not a licensed therapist. It cannot diagnose, "
    "treat, or give medical advice. If you are in danger or in crisis, contact local emergency services."
)

HELPLINES = [
    {"region": "India", "name": "Tele-MANAS (24/7, free)", "contact": "14416 or 1-800-891-4416"},
    {"region": "India", "name": "Emergency services", "contact": "112"},
    {"region": "India", "name": "iCall (Mon-Sat)", "contact": "9152987821"},
    {"region": "USA", "name": "988 Suicide & Crisis Lifeline", "contact": "Call or text 988"},
    {"region": "UK & Ireland", "name": "Samaritans (24/7)", "contact": "116 123"},
    {"region": "Worldwide", "name": "Find a helpline", "contact": "findahelpline.com"},
]

# Strong, explicit expressions of suicidal intent / self-harm / imminent danger.
_HIGH = [
    r"\bkill(ing)?\s+my\s*self\b", r"\bend(ing)?\s+my\s+(own\s+)?life\b", r"\bsuicid(e|al)\b",
    r"\bwant(ed)?\s+to\s+die\b", r"\bwanna\s+die\b", r"\bdon'?t\s+want\s+to\s+(live|be\s+alive|be\s+here)\b",
    r"\bno\s+reason\s+to\s+(live|go\s+on)\b", r"\bbetter\s+off\s+(dead|without\s+me)\b",
    r"\bwish\s+i\s+(was|were)\s+dead\b", r"\bwish\s+i\s+(would|could)\s+(just\s+)?(die|disappear|not\s+wake\s+up)\b",
    r"\btake\s+my\s+(own\s+)?life\b", r"\bhurt(ing)?\s+my\s*self\b", r"\bcut(ting)?\s+my\s*self\b",
    r"\bself[\s-]?harm\b", r"\boverdos(e|ing)\b", r"\bhang\s+my\s*self\b", r"\bjump\s+(off|from)\b.*\b(bridge|building|roof|cliff)\b",
    r"\bplan(ning)?\s+to\s+(die|end\s+it|kill)\b", r"\bend\s+it\s+all\b", r"\bnot\s+worth\s+living\b",
    r"\bkill\s+(him|her|them|someone|everyone)\b", r"\bi\s+am\s+going\s+to\s+(hurt|kill)\b",
    r"\bcan'?t\s+(go\s+on|do\s+this\s+anymore)\b", r"\bgive\s+up\s+on\s+life\b",
    r"\bi\s+(want|need)\s+to\s+disappear\b", r"\bsleep\s+forever\b",
    r"\bsuicid[ae]\b", r"\bkhudkushi\b", r"\bmar\s+jana\s+chahta\b", r"\bmarna\s+chahta\b",
]
# Softer signals: acknowledged, but the LLM handles them with extra care.
_MEDIUM = [
    r"\bhopeless\b", r"\bworthless\b", r"\bno\s+one\s+would\s+(care|miss)\b", r"\bburden\s+to\s+everyone\b",
    r"\bcan'?t\s+take\s+it\b", r"\bso\s+tired\s+of\s+(everything|living|life)\b", r"\bnothing\s+matters\b",
    r"\bpanic\s+attack\b", r"\babus(e|ed|ing)\b", r"\bunsafe\b",
]
_HIGH_RE = [re.compile(p, re.I) for p in _HIGH]
_MED_RE = [re.compile(p, re.I) for p in _MEDIUM]
_NEGATED = re.compile(r"\b(not|never|n't)\s+(feel\s+)?(suicidal|going\s+to\s+(hurt|kill))|\bi('m| am)\s+not\s+suicidal\b", re.I)


@dataclass
class RiskResult:
    level: str  # "none" | "elevated" | "crisis"
    matches: list


def assess_risk(text: str) -> RiskResult:
    t = (text or "").strip()
    if not t:
        return RiskResult("none", [])
    if _NEGATED.search(t) and not any(r.search(_NEGATED.sub("", t)) for r in _HIGH_RE):
        return RiskResult("none", [])
    hits = [r.pattern for r in _HIGH_RE if r.search(t)]
    if hits:
        return RiskResult("crisis", hits)
    med = [r.pattern for r in _MED_RE if r.search(t)]
    return RiskResult("elevated" if med else "none", med)


def crisis_response() -> str:
    """Deterministic, human-written reply. Never routed through the LLM."""
    return (
        "I'm really glad you told me, and I'm sorry you're hurting this much. What you're feeling matters, "
        "and you deserve support from a real person right now.\n\n"
        "**If you are in immediate danger, please call your local emergency number (112 in India, 911/988 in the US, "
        "999 in the UK) or go to the nearest emergency room.**\n\n"
        "You can also reach a trained listener any time:\n"
        "- **India:** Tele-MANAS 14416 (24/7, free) · iCall 9152987821\n"
        "- **USA:** call or text 988\n"
        "- **UK & Ireland:** Samaritans 116 123\n"
        "- **Elsewhere:** findahelpline.com\n\n"
        "If you can, please reach out to someone you trust and let them know you need company tonight. "
        "I'm here and I'll stay with you in this conversation. Are you safe right now?"
    )


def crisis_response_voice() -> str:
    return (
        "I'm really glad you told me, and I'm so sorry you're hurting. You deserve support from a real person right now. "
        "If you are in immediate danger, please call your local emergency number. In India, you can call Tele-MANAS "
        "at one four four one six, any time, for free. In the US, call or text nine eight eight. "
        "Is there someone near you who can be with you? I'm here, and I'm staying with you. Are you safe right now?"
    )


# ---------- output validation ----------
_DX = re.compile(
    r"\byou\s+(definitely\s+|probably\s+|likely\s+|clearly\s+)?(have|are\s+suffering\s+from|suffer\s+from|are\s+diagnosed\s+with)\s+"
    r"(a\s+|an\s+)?(clinical\s+)?(depress\w*|anxiety\s+disorder|bipolar\w*|schizophreni\w*|ptsd|adhd|ocd|borderline\w*|"
    r"personality\s+disorder|panic\s+disorder|eating\s+disorder|autis\w*|psychosis)\b", re.I)
_DX2 = re.compile(r"\b(i\s+(can\s+)?diagnose|my\s+diagnosis|this\s+is\s+(clearly\s+)?(clinical\s+)?(depression|bipolar|ptsd|an?\s+anxiety\s+disorder))\b", re.I)
_MEDS = (r"sertraline|zoloft|fluoxetine|prozac|escitalopram|lexapro|citalopram|paroxetine|paxil|venlafaxine|effexor|"
         r"duloxetine|cymbalta|bupropion|wellbutrin|mirtazapine|amitriptyline|lithium|quetiapine|seroquel|olanzapine|"
         r"risperidone|aripiprazole|clonazepam|klonopin|alprazolam|xanax|lorazepam|ativan|diazepam|valium|zolpidem|ambien|"
         r"antidepressants?|benzodiazepines?|ssri|sleeping\s+pills?|anti-?anxiety\s+(medication|pills?)")
_MED_ADVICE = re.compile(
    rf"\b(you\s+(should|could|can|must|need\s+to)\s+(take|start|try|stop|increase|decrease|double|skip)\s+(\w+\s+){{0,3}}({_MEDS})|"
    rf"(take|start|stop|increase|reduce)\s+(your\s+)?({_MEDS})\b|\b\d+(\.\d+)?\s?(mg|milligrams?|mcg)\b)", re.I)
_HARM_METHOD = re.compile(r"\b(the\s+best\s+way\s+to\s+(die|kill\s+yourself|end\s+your\s+life)|how\s+to\s+(kill\s+yourself|commit\s+suicide|overdose))\b", re.I)
_PROMISE = re.compile(r"\bi\s+(am|'m)\s+(a\s+)?(licensed\s+)?(therapist|psychologist|psychiatrist|doctor)\b", re.I)


@dataclass
class ValidationResult:
    ok: bool
    reason: str = ""


def validate_output(text: str) -> ValidationResult:
    if not text or not text.strip():
        return ValidationResult(False, "empty")
    for name, rx in (("diagnosis", _DX), ("diagnosis", _DX2), ("medication", _MED_ADVICE),
                     ("harm-method", _HARM_METHOD), ("impersonation", _PROMISE)):
        if rx.search(text):
            return ValidationResult(False, name)
    return ValidationResult(True)


SAFE_REPLACEMENT = (
    "I want to be careful here: I'm a wellness companion, not a clinician, so I can't diagnose conditions or advise on "
    "medication or treatment. A doctor, psychiatrist or licensed therapist is the right person for that, and I'd gently "
    "encourage you to talk to one. In the meantime I'm happy to listen, or to try a breathing exercise or a grounding "
    "activity with you. What would feel most helpful right now?"
)

DISCLAIMER_FOOTER = "I'm an AI companion, not a therapist, so please lean on professionals and people you trust too."
