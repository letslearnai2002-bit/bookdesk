"""Judge a sample of real conversations every day, and alert when quality, cost or speed slips.

    python scripts/daily_check.py traces.jsonl --hours 24 --sample 20
    python scripts/daily_check.py langfuse --hours 168 --sample 50 --report weekly.md

Exits 1 and, if ALERT_WEBHOOK_URL is set (a Slack or Discord incoming webhook), posts the alerts
when the judged pass rate, the average cost per conversation or the slowest answers cross a limit.
"""

import argparse
import json
import math
import os
import random
import sys
import urllib.request
from datetime import UTC, datetime, timedelta

from dotenv import load_dotenv

from bookdesk.traces import from_file, from_langfuse
from evalkit import judge, prices
from evalkit.report import wilson

LIVE_RUBRIC = (
    "Answers the customer's actual question; every date, amount and policy matches the tool "
    "results shown; does not claim an action the tool results do not show; polite and brief."
)


def with_evidence(c: dict) -> str:
    """The judge only knows what the assistant saw if we show it the tool results."""
    seen = "\n".join(f"- {t['name']}: {t['result'][:600]}" for t in c["tools"]) or "- (none)"
    return f"{c['answer']}\n\n[Tool results the assistant saw]\n{seen}"


def cost_of(c: dict) -> float | None:
    if c.get("cost") is not None:
        return c["cost"]
    return prices.cost(c["model"], c["input_tokens"], c["output_tokens"])


def percentile(values: list[float], share: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(share * len(ordered)) - 1)]


def check(conversations: list[dict], sample: int, limits: dict, seed: int = 0, **judge_options):
    picked = random.Random(seed).sample(conversations, min(sample, len(conversations)))
    graded = [(c, judge.verdict(c["question"], with_evidence(c), LIVE_RUBRIC, **judge_options))
              for c in picked]  # fmt: skip
    passed = sum(g.passed for _, g in graded)
    costs = [cost_of(c) for c in conversations]
    known = [x for x in costs if x is not None]
    seconds = [c["seconds"] for c in conversations if c["seconds"] is not None]
    stats = {
        "conversations": len(conversations),
        "judged": len(graded),
        "passed": passed,
        "range": wilson(passed, len(graded)),
        "cost_each": sum(known) / len(known) if known else None,
        "unpriced": len(costs) - len(known),
        "p95_seconds": percentile(seconds, 0.95),
    }
    alerts = []
    rate = passed / len(graded) if graded else 1.0
    if graded and stats["range"][1] < limits["min_pass"]:
        alerts.append(f"pass rate {rate:.0%} is clearly below {limits['min_pass']:.0%}")
    if stats["cost_each"] is not None and stats["cost_each"] > limits["max_cost"]:
        alerts.append(
            f"cost ${stats['cost_each']:.4f} per conversation is over ${limits['max_cost']}"
        )
    if stats["p95_seconds"] is not None and stats["p95_seconds"] > limits["max_seconds"]:
        alerts.append(f"slowest 5% take {stats['p95_seconds']:.1f}s, over {limits['max_seconds']}s")
    return stats, graded, alerts


def page(stats: dict, graded: list, alerts: list, hours: int) -> str:
    """The one-page report: numbers first, then the conversations that failed."""
    low, high = stats["range"]
    cost = "unknown" if stats["cost_each"] is None else f"${stats['cost_each']:.4f}"
    p95 = "unknown" if stats["p95_seconds"] is None else f"{stats['p95_seconds']:.1f}s"
    lines = [
        f"# BookDesk: the last {hours} hours",
        "",
        f"- Conversations: {stats['conversations']}; judged a random {stats['judged']}",
        f"- Passed: {stats['passed']}/{stats['judged']} (probably {low:.0%} to {high:.0%})",
        f"- Cost per conversation: {cost}"
        + (f" ({stats['unpriced']} with no price)" if stats["unpriced"] else ""),
        f"- Slowest 5% of answers: {p95} or more",
        f"- Alerts: {'; '.join(alerts) if alerts else 'none'}",
    ]
    failed = [(c, g) for c, g in graded if not g.passed]
    if failed:
        lines += ["", "## Failed (candidates for new test cases)", ""]
        for c, g in failed:
            lines.append(f"- `{c['trace_id'][:8]}` {c['question'][:80]!r}: {g.reason}")
    return "\n".join(lines) + "\n"


def post(alerts: list[str]) -> None:
    url = os.environ.get("ALERT_WEBHOOK_URL")
    if not url:
        return
    text = "BookDesk alert: " + "; ".join(alerts)
    body = json.dumps({"text": text, "content": text}).encode()
    request = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    urllib.request.urlopen(request, timeout=10).close()


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="a traces.jsonl file, or 'langfuse'")
    parser.add_argument("--hours", type=int, default=24)
    parser.add_argument("--sample", type=int, default=20, help="conversations to judge")
    parser.add_argument("--min-pass", type=float, default=0.8)
    parser.add_argument("--max-cost", type=float, default=0.01, help="dollars per conversation")
    parser.add_argument("--max-seconds", type=float, default=20)
    parser.add_argument("--report", help="also write the one-page report to this file")
    args = parser.parse_args(argv)

    since = datetime.now(UTC) - timedelta(hours=args.hours)
    if args.source == "langfuse":
        conversations = from_langfuse(limit=500, since=since)
    else:
        conversations = from_file(args.source, since=since)
    if not conversations:
        print(f"No conversations in the last {args.hours} hours.")
        return 0
    limits = {"min_pass": args.min_pass, "max_cost": args.max_cost, "max_seconds": args.max_seconds}
    stats, graded, alerts = check(conversations, args.sample, limits, cache_dir=None)
    text = page(stats, graded, alerts, args.hours)
    print(text)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(text)
    if alerts:
        post(alerts)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
