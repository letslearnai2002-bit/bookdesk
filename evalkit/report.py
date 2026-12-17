"""Turn results into a pass rate, a table by tag, and the list of failures."""

import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from evalkit.runner import Result


def summary(results: list[Result]) -> str:
    passed = sum(r.passed for r in results)
    lines = [f"Pass rate: {passed}/{len(results)} ({passed / max(len(results), 1):.0%})", ""]

    by_tag: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        for tag in r.case.tags or ["(none)"]:
            by_tag[tag].append(r.passed)
    lines.append(f"{'tag':<22}{'passed':>10}")
    for tag, outcomes in sorted(by_tag.items(), key=lambda kv: sum(kv[1]) / len(kv[1])):
        lines.append(f"{tag:<22}{sum(outcomes):>6}/{len(outcomes):<3}")

    failures = [r for r in results if not r.passed]
    if failures:
        lines += ["", "Failures:"]
        for r in failures:
            why = r.error or "; ".join(f"{g.name}: {g.reason}" for g in r.grades if not g.passed)
            lines.append(f"  {r.case.id} (run {r.run + 1}): {why}")
    return "\n".join(lines)


def save(results: list[Result], folder: str | Path = "runs", label: str = "") -> Path:
    path = Path(folder) / f"{datetime.now():%Y%m%d-%H%M%S}{'-' + label if label else ''}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [{**asdict(r), "passed": r.passed} for r in results]
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return path
