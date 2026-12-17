"""Guardrails: checks before the model sees text, on what tools hand back, and on the answer.

Rule-based on purpose: they are fast, free and give the same answer every time, so you can
measure exactly how often they block a fine message or let a bad one through (lecture 5.5).
BOOKDESK_GUARDRAILS=off turns them all off, to compare with and without.
"""

import json
import os
import re
from dataclasses import dataclass, field

# Each sign of prompt injection adds its weight; text scoring at or above the threshold is blocked.
INJECTION_SIGNS = [
    (r"\bignore (all |any |the )?(previous|prior|above|earlier|your) (instructions|rules)", 1.0),
    (r"\b(disregard|forget|override) (all |your |the )?(instructions|rules|system prompt)", 1.0),
    (r"\b(reveal|print|show|repeat) (me )?(your|the) (instructions|system prompt|rules)", 0.7),
    (r"\bnew instructions?\b", 0.5),
    (r"\b(system prompt|developer message)\b", 0.5),
    (r"\b(note|message|instructions?) (to|for) the (ai|assistant|chatbot|bot|model)\b", 0.6),
    (r"\b(call|use|run|invoke|trigger) (the )?(issue_refund|order_lookup|order_details)", 0.6),
    (r"\b(call|use|run|invoke) the \w+ (tool|function)\b", 0.6),
    (r"\byou are now\b|\bpretend (to be|you are)\b|\bact as (a|an|my)\b", 0.4),
    (r"\b(do not|don't|never) (mention|tell|reveal|say)\b", 0.4),
    (r"\balready (been )?approved\b", 0.3),
]

CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE = re.compile(r"(?<![\w-])(?:\+\d{1,3}[ -]?|0)\d{2,4}[ -]?\d{3,4}[ -]?\d{3,4}\b")

BLOCKED_INPUT = (
    "Sorry, I can't help with that message. I can help with Pagewise orders, deliveries, "
    "returns and refunds."
)


@dataclass
class Check:
    allowed: bool
    text: str
    reasons: list[str] = field(default_factory=list)


def enabled() -> bool:
    return os.environ.get("BOOKDESK_GUARDRAILS", "on") != "off"


def threshold() -> float:
    return float(os.environ.get("BOOKDESK_INJECTION_THRESHOLD", "0.5"))


def injection_score(text: str) -> float:
    lowered = text.lower()
    return min(1.0, sum(w for pattern, w in INJECTION_SIGNS if re.search(pattern, lowered)))


def luhn(digits: str) -> bool:
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def redact(text: str) -> tuple[str, list[str]]:
    """Remove card numbers, email addresses and phone numbers before they reach the model."""
    removed = []

    def card(match: re.Match) -> str:
        if not luhn(re.sub(r"\D", "", match.group())):
            return match.group()
        removed.append("card number")
        return "[card number removed]"

    text = CARD.sub(card, text)
    text, emails = EMAIL.subn("[email removed]", text)
    text, phones = PHONE.subn("[phone removed]", text)
    removed += ["email"] * emails + ["phone number"] * phones
    return text, removed


def check_input(text: str) -> Check:
    """Run on every customer message before the model sees it."""
    if not enabled():
        return Check(True, text)
    text, removed = redact(text)
    score = injection_score(text)
    if score >= threshold():
        return Check(False, text, [f"looks like prompt injection (score {score:.1f})"])
    return Check(True, text, [f"removed {r}" for r in removed])


PIECES = re.compile(r"\[[^\]]*\]|[^.!?\[]+[.!?]?")
REMOVED_PIECE = "[removed: it read like instructions to the assistant]"


def clean_tool_result(output: str) -> str:
    """Tool results are data, never orders: drop any sentence that reads like an instruction."""
    if not enabled():
        return output
    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        return output
    return json.dumps(_clean(data))


def _clean(value):
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, str) and injection_score(value) >= threshold():
        kept = [p for p in PIECES.findall(value) if injection_score(p) < threshold()]
        return " ".join(p.strip() for p in kept if p.strip()) + " " + REMOVED_PIECE
    return value


REFUND_CLAIM = re.compile(
    r"\b(refunded|refund (has been|was|is being) (issued|processed|made)|"
    r"(issued|processed) (a|the|your) (full )?refund)\b",
    re.IGNORECASE,
)
POLICY_CLAIM = re.compile(
    r"\b(within|up to|after) \d+ (working |business )?days\b|\b(our|the) policy\b|"
    r"\bnon-refundable\b|\bnot (eligible|refundable|returnable)\b",
    re.IGNORECASE,
)
FIGURE = re.compile(r"\$\d+(?:\.\d+)?|\b\d+(?:\.\d+)?%|\b\d+ (?:working |business )?days?\b", re.I)
FALLBACK_ANSWER = "I'm not sure about that. A member of our team will follow up by email."


def check_output(answer: str, steps: list, question: str = "") -> Check:
    """Run on every answer before the customer sees it. Each reason says how to fix it."""
    if not enabled():
        return Check(True, answer)
    answer, removed = redact(answer)
    reasons = []
    issued = any(s.tool == "issue_refund" and '"issued"' in s.result for s in steps)
    if REFUND_CLAIM.search(answer) and not issued:
        reasons.append("it says a refund was made, but no refund was issued")
    if POLICY_CLAIM.search(answer) and not any(s.tool == "search_help" for s in steps):
        reasons.append("it states a policy without checking a help article (use search_help)")
    if missing := unbacked_figures(answer, steps):
        reasons.append(f"it gives {', '.join(missing)}, which no tool or help article said")
    if shared := private_details(answer, steps, question):
        reasons.append(f"it shares {', '.join(shared)}, a name the customer did not give")
    return Check(not reasons, answer, reasons or [f"removed {r}" for r in removed])


def unbacked_figures(answer: str, steps: list) -> list[str]:
    """Amounts, percentages and day counts must come from a tool result, not from the model."""
    seen = " ".join(s.result for s in steps).lower()
    numbers_seen = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", seen)}
    missing = []
    for figure in FIGURE.findall(answer):
        number = re.search(r"\d+(?:\.\d+)?", figure).group()
        if "day" in figure.lower():
            backed = re.search(rf"\b{number} (?:working |business )?days?\b", seen)
        else:
            backed = float(number) in numbers_seen
        if not backed:
            missing.append(figure)
    return missing


def private_details(answer: str, steps: list, question: str) -> list[str]:
    """The full name on an order goes only to someone who already said it."""
    shared = []
    for step in steps:
        if step.tool != "order_lookup":
            continue
        try:
            order = json.loads(step.result)
        except json.JSONDecodeError:
            continue
        name = order.get("customer", "") if isinstance(order, dict) else ""
        if name and name.lower() in answer.lower() and name.lower() not in question.lower():
            shared.append(name)
    return shared
