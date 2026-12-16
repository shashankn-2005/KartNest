"""Deterministic ticket classifier: intent, urgency, sentiment, priority and a confidence score."""
import re

INTENT_KW = {  # order = tie-break priority
    "payment_failure": ["deducted", "debited", "payment failed", "charged", "money gone", "paid via",
                        "charged twice", "double charge", "amount debited"],
    "warranty": ["warranty", "stopped working", "not working", "replacement", "making a loud noise",
                 "faulty", "defect"],
    "refund": ["refund", "money back"],
    "return": ["return", "exchange", "does not fit", "doesn't fit"],
    "delivery_delay": ["not arrived", "delivery", "tracking", "where is my order", "delayed", "due"],
}
STRONG_NEG = ["third time", "joke", "worst", "furious", "scam", "fraud", "consumer court", "legal notice",
              "everywhere", "useless", "ridiculous", "unacceptable", "nobody replied", "disgusting", "lawyer"]
MILD_NEG = ["failed", "problem", "disappointed", "stopped", "cracked", "not arrived", "complain", "not working",
            "damaged", "broken", "error", "issue"]
DEFECT_RE = re.compile(r"\b(crack(ed)?|damag(ed|e)|broken|defect(ive)?|faulty|flicker(ing)?|torn|"
                       r"wrong item|not charging|does not charge)\b", re.I)


def _count(words, text):
    return sum(1 for w in words if re.search(r"\b" + re.escape(w) + r"\b", text))


def has_defect(text):
    return bool(DEFECT_RE.search(text or ""))


def classify(text, low_conf_threshold=0.60):
    raw = text or ""
    low = raw.lower()
    hits = {i: _count(k, low) for i, k in INTENT_KW.items()}
    order = list(INTENT_KW)
    best = max(order, key=lambda i: (hits[i], -order.index(i)))
    if hits[best] == 0:
        intent, conf = "other", 0.40
    else:
        intent = best
        conf = min(0.95, 0.55 + 0.20 * hits[best])
        if any(h > 0 for i, h in hits.items() if i != best):
            conf -= 0.15

    letters = [c for c in raw if c.isalpha()]
    caps = (sum(1 for c in letters if c.isupper()) / len(letters)) if letters else 0
    strong = _count(STRONG_NEG, low) + (1 if caps > 0.5 and len(raw) >= 20 else 0) + (1 if raw.count("!") >= 2 else 0)
    mild = _count(MILD_NEG, low)
    sentiment = "strongly_negative" if strong >= 2 else ("negative" if strong == 1 or mild >= 1 else "neutral")

    if intent == "payment_failure":
        priority = "P1"
    elif sentiment == "strongly_negative" or has_defect(raw):
        priority = "P2"
    elif intent in ("warranty", "refund", "return", "delivery_delay"):
        priority = "P3"
    else:
        priority = "P4"
    urgency = {"P1": "high", "P2": "high", "P3": "medium", "P4": "low"}[priority]
    conf = round(max(0.0, conf), 2)
    return {"intent": intent, "urgency": urgency, "sentiment": sentiment, "confidence": conf,
            "priority": priority, "manual_queue": int(conf < low_conf_threshold)}


SLA_LIMITS_MIN = {"P1": (15, 240), "P2": (60, 480), "P3": (240, 1440), "P4": (480, 4320)}  # Handbook 2.2
