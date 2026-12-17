"""Turn an evalkit report into a short pull-request comment.

python scripts/pr_comment.py eval-report.txt > comment.md
"""

import re
import sys
from pathlib import Path

MARKER = "<!-- evalkit -->"


def comment(report: str) -> str:
    def find(pattern: str, default: str = "not found") -> str:
        match = re.search(pattern, report, re.MULTILINE)
        return match.group(1).strip() if match else default

    verdict = find(r"^((?:PASS|FAIL).*)$", "no verdict (did the run finish?)")
    icon = "✅" if verdict.startswith("PASS") else "❌"
    lines = [
        MARKER,
        f"### {icon} Evals: {find(r'^Pass rate: (.*?);')}",
        "",
        f"- {verdict}",
        f"- Likely true pass rate: {find(r'the true rate is probably (between .*)$')}",
        f"- Cost of this run: {find(r'cost: (.*)$')}",
    ]
    if retried := find(r"^(Re-ran .*)$", ""):
        lines.append(f"- {retried}")
    if not_run := find(r"^(NOT RUN: .*)$", ""):
        lines.append(f"- **{not_run}**")
    failures = re.findall(r"^  (\S+) \(run \d+\): (.*)$", report, re.MULTILINE)
    if failures:
        lines += ["", "<details><summary>Failures</summary>", ""]
        lines += [f"- `{case}`: {why[:200]}" for case, why in failures[:30]]
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(comment(Path(sys.argv[1]).read_text(encoding="utf-8")), end="")
