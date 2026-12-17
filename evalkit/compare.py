"""Compare two saved runs of the same test set: what got fixed, what broke, and is it real?"""

import json
import math
from collections import defaultdict
from pathlib import Path

from evalkit.report import wilson


def load(path: str | Path) -> dict[str, list[bool]]:
    """Pass/fail of every run of every case in a saved run file."""
    outcomes: dict[str, list[bool]] = defaultdict(list)
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    for row in rows:
        if row.get("error") != "skipped: the cost cap was reached":
            outcomes[row["case"]["id"]].append(row["passed"])
    return dict(outcomes)


def costs(path: str | Path) -> float | None:
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    values = [row.get("cost") for row in rows]
    return None if any(v is None for v in values) else sum(values)


def sign_test(better: int, worse: int) -> float:
    """Chance of a split at least this uneven if neither version were really better."""
    n = better + worse
    if n == 0:
        return 1.0
    k = min(better, worse)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def compare(old_path: str | Path, new_path: str | Path) -> str:
    old, new = load(old_path), load(new_path)
    shared = sorted(set(old) & set(new))
    lines = [f"{len(shared)} cases in both runs"]
    if missing := sorted(set(old) ^ set(new)):
        lines.append(f"  ignored {len(missing)} cases that are only in one run")

    for name, runs, path in (("old", old, old_path), ("new", new, new_path)):
        passed = sum(sum(runs[c]) for c in shared)
        total = sum(len(runs[c]) for c in shared)
        low, high = wilson(passed, total)
        dollars = costs(path)
        spend = "unknown" if dollars is None else f"${dollars:.4f}"
        lines.append(
            f"  {name}: {passed}/{total} ({passed / max(total, 1):.0%}, range {low:.0%}-{high:.0%})"
            f"  cost {spend}  [{Path(path).name}]"
        )

    fixed, broke = [], []
    for case in shared:
        before = sum(old[case]) / len(old[case])
        after = sum(new[case]) / len(new[case])
        if after > before:
            fixed.append((case, before, after))
        elif after < before:
            broke.append((case, before, after))
    for title, changed in (("Better in new", fixed), ("Worse in new", broke)):
        if changed:
            lines += ["", f"{title}:"]
            lines += [f"  {c}: passed {b:.0%} of runs, now {a:.0%}" for c, b, a in changed]

    p = sign_test(len(fixed), len(broke))
    lines.append("")
    if len(fixed) + len(broke) == 0:
        lines.append("Verdict: no case changed.")
    elif p < 0.05:
        which = "new" if len(fixed) > len(broke) else "old"
        lines.append(
            f"Verdict: {which} is better ({len(fixed)} better, {len(broke)} worse; p={p:.3f})."
        )
    else:
        lines.append(
            f"Verdict: can't tell yet ({len(fixed)} better, {len(broke)} worse; p={p:.2f}). "
            "Add repeats or cases before deciding."
        )
    return "\n".join(lines)
