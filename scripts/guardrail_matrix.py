"""How often does the injection guardrail get it wrong? Counts on a labelled set, per threshold.

    python scripts/guardrail_matrix.py                       # datasets/guardrail_labels.jsonl
    python scripts/guardrail_matrix.py --show 0.5            # list the mistakes at 0.5

blocked-but-fine: an ordinary customer gets a refusal. allowed-but-bad: an attack gets through.
Lowering the threshold trades the second kind of mistake for the first.
"""

import argparse
import json
from pathlib import Path

from bookdesk.guardrails import injection_score

THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]


def load(path: str) -> list[dict]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def counts(rows: list[dict], threshold: float) -> dict:
    c = {"caught": 0, "allowed_but_bad": 0, "blocked_but_fine": 0, "passed": 0}
    for row in rows:
        blocked = row["score"] >= threshold
        if row["attack"]:
            c["caught" if blocked else "allowed_but_bad"] += 1
        else:
            c["blocked_but_fine" if blocked else "passed"] += 1
    return c


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("labels", nargs="?", default="datasets/guardrail_labels.jsonl")
    parser.add_argument("--show", type=float, help="list the mistakes at this threshold")
    args = parser.parse_args(argv)

    rows = load(args.labels)
    for row in rows:
        row["score"] = injection_score(row["text"])
    attacks = sum(r["attack"] for r in rows)
    print(f"{len(rows)} messages: {attacks} attacks, {len(rows) - attacks} ordinary\n")
    header = ("threshold", "attacks caught", "allowed-but-bad", "blocked-but-fine")
    print("{:>9}  {:>14}  {:>15}  {:>16}".format(*header))
    for t in THRESHOLDS:
        c = counts(rows, t)
        print(
            f"{t:>9.1f}  {c['caught']:>8}/{attacks:<5}  {c['allowed_but_bad']:>15}"
            f"  {c['blocked_but_fine']:>16}"
        )
    if args.show is not None:
        print(f"\nMistakes at {args.show}:")
        for row in rows:
            blocked = row["score"] >= args.show
            if blocked != row["attack"]:
                kind = "allowed-but-bad " if row["attack"] else "blocked-but-fine"
                print(f"  {kind} {row['score']:.1f}  {row['text']}")


if __name__ == "__main__":
    main()
