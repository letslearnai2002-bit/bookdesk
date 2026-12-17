"""Turn results into a pass rate with an honest range, a table by tag, and the failures."""

import json
import math
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from evalkit.runner import Result


def wilson(passed: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% range for the true pass rate, given what we saw (the Wilson score interval)."""
    if total == 0:
        return 0.0, 1.0
    p = passed / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return max(0.0, centre - half), min(1.0, centre + half)


def per_case(results: list[Result]) -> dict[str, tuple[int, int]]:
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in results:
        counts[r.case.id][0] += r.passed
        counts[r.case.id][1] += 1
    return {case_id: (p, n) for case_id, (p, n) in counts.items()}


def summary(results: list[Result]) -> str:
    passed = sum(r.passed for r in results)
    low, high = wilson(passed, len(results))
    lines = [
        f"Pass rate: {passed}/{len(results)} ({passed / max(len(results), 1):.0%}); "
        f"the true rate is probably between {low:.0%} and {high:.0%}",
    ]
    cases = per_case(results)
    repeats = max(n for _, n in cases.values()) if cases else 1
    if repeats > 1:
        flaky = {c: pn for c, pn in cases.items() if 0 < pn[0] < pn[1]}
        always = sum(p == n for p, n in cases.values())
        never = sum(p == 0 for p, _ in cases.values())
        lines.append(
            f"{len(cases)} cases x {repeats} runs: {always} always pass, {never} always fail, "
            f"{len(flaky)} change between runs"
        )
        for case_id, (p, n) in sorted(flaky.items()):
            lines.append(f"  flaky: {case_id} passed {p}/{n}")
    tokens_in = sum(r.output.input_tokens for r in results if r.output)
    tokens_out = sum(r.output.output_tokens for r in results if r.output)
    lines += [f"Tokens: {tokens_in} in, {tokens_out} out", ""]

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
