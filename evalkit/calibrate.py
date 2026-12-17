"""Can you trust the judge? Label answers yourself, then measure how often the judge agrees.

1. python -m evalkit calibrate export runs/<run>.json   -> labels.csv (fill in your_label)
2. python -m evalkit calibrate score labels.csv         -> agreement and where you disagree
"""

import csv
import json
from pathlib import Path

COLUMNS = ["id", "question", "answer", "rubric", "judge", "judge_reason", "your_label"]


def export(run_file: str | Path, out: str | Path = "labels.csv", limit: int = 30) -> int:
    rows = []
    for r in json.loads(Path(run_file).read_text(encoding="utf-8")):
        judged = [g for g in r["grades"] if g["name"] == "judge"]
        if judged and r["output"]:
            rows.append({
                "id": r["case"]["id"],
                "question": r["case"]["input"],
                "answer": r["output"]["answer"],
                "rubric": r["case"]["expect"]["rubric"],
                "judge": "pass" if judged[0]["passed"] else "fail",
                "judge_reason": judged[0]["reason"],
                "your_label": "",
            })  # fmt: skip
    rows = rows[:limit]
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def score(labels: str | Path) -> dict:
    with open(labels, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["your_label"].strip().lower() in {"pass", "fail"}]
    if not rows:
        raise SystemExit("No rows labelled yet: put pass or fail in the your_label column.")
    you = [r["your_label"].strip().lower() == "pass" for r in rows]
    judge = [r["judge"] == "pass" for r in rows]
    agree = sum(a == b for a, b in zip(you, judge, strict=True))
    too_kind = [r["id"] for r, y, j in zip(rows, you, judge, strict=True) if j and not y]
    too_harsh = [r["id"] for r, y, j in zip(rows, you, judge, strict=True) if y and not j]
    return {
        "labelled": len(rows),
        "agreement": agree / len(rows),
        "kappa": kappa(you, judge),
        "too_kind": too_kind,
        "too_harsh": too_harsh,
    }


def kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's kappa: agreement beyond what two coin-flippers with the same habits would get."""
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def describe(result: dict) -> str:
    lines = [
        f"Labelled: {result['labelled']}",
        f"Judge agrees with you: {result['agreement']:.0%} (kappa {result['kappa']:.2f})",
        f"Judge too kind (passed, you failed): {', '.join(result['too_kind']) or 'none'}",
        f"Judge too harsh (failed, you passed): {', '.join(result['too_harsh']) or 'none'}",
        "Aim for 85% or more; read the disagreements and fix the rubric or the judge prompt.",
    ]
    return "\n".join(lines)
