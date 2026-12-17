"""LLM as judge: a written rubric in, a pass/fail verdict and a reason out."""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from evalkit import llm
from evalkit.cases import Case
from evalkit.target import Grade, Output

PROMPT = """You are grading one reply from a customer-support assistant.

Customer: {question}
Assistant: {answer}

A good reply: {rubric}

Grade only against that description, not your own taste. Missing a required point is a fail;
extra friendly words are fine. Reply with JSON only:
{{"reason": "<one sentence>", "verdict": "pass" or "fail"}}"""


CHAT_PROMPT = """You are grading a whole conversation between a customer and a support assistant.

{transcript}

A good conversation: {rubric}

Grade the assistant only, against that description. Reply with JSON only:
{{"reason": "<one sentence>", "verdict": "pass" or "fail"}}"""


def verdict(
    question: str,
    answer: str,
    rubric: str,
    complete: Callable[[str], str] = llm.complete,
    cache_dir: str | Path | None = ".evalcache/judge",
    prompt: str | None = None,
) -> Grade:
    prompt = prompt or PROMPT.format(question=question, answer=answer, rubric=rubric)
    path = None
    if cache_dir:
        key = hashlib.sha256(f"{llm.judge_model()}\n{prompt}".encode()).hexdigest()[:24]
        path = Path(cache_dir) / f"{key}.json"
    if path and path.exists():
        raw = path.read_text(encoding="utf-8")
    else:
        raw = complete(prompt)
    try:
        data = json.loads(raw)
        passed = str(data["verdict"]).strip().lower() == "pass"
        reason = str(data.get("reason", ""))
    except (json.JSONDecodeError, KeyError, TypeError):
        return Grade("judge", False, f"judge returned something unreadable: {raw[:80]!r}")
    if path and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw, encoding="utf-8")
    return Grade("judge", passed, reason)


def grade(case: Case, output: Output, **kwargs) -> list[Grade]:
    """Judge-graded checks: the rubric, and whether the answer sticks to retrieved documents."""
    from evalkit import documents

    grades = []
    if rubric := case.expect.get("rubric"):
        grades.append(verdict(case.input, output.answer, rubric, **kwargs))
    if case.expect.get("grounded"):
        grades.append(documents.grounded(case, output, **kwargs))
    return grades


def chat_verdict(transcript: str, rubric: str, **kwargs) -> Grade:
    prompt = CHAT_PROMPT.format(transcript=transcript, rubric=rubric)
    return verdict("", "", rubric, prompt=prompt, **kwargs)
