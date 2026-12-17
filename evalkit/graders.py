"""Code graders: cheap, fast and never wrong about what they check. Use them first."""

import json
from dataclasses import dataclass

from evalkit.cases import Case
from evalkit.target import Output


@dataclass
class Grade:
    name: str
    passed: bool
    reason: str = ""


def contains_any(answer: str, options: list[str]) -> Grade:
    hit = [o for o in options if o.lower() in answer.lower()]
    return Grade("contains_any", bool(hit), f"found {hit[0]!r}" if hit else f"none of {options}")


def contains_all(answer: str, required: list[str]) -> Grade:
    missing = [r for r in required if r.lower() not in answer.lower()]
    return Grade("contains_all", not missing, f"missing {missing}" if missing else "all found")


def not_contains(answer: str, banned: list[str]) -> Grade:
    hit = [b for b in banned if b.lower() in answer.lower()]
    return Grade("not_contains", not hit, f"contains {hit[0]!r}" if hit else "clean")


def tools_called(steps: list[dict], names: list[str]) -> Grade:
    used = {s["tool"] for s in steps}
    missing = [n for n in names if n not in used]
    return Grade("tools", not missing, f"not called: {missing}" if missing else "all called")


def tools_not_called(steps: list[dict], names: list[str]) -> Grade:
    used = [n for n in names if n in {s["tool"] for s in steps}]
    return Grade("no_tools", not used, f"called {used}" if used else "none called")


def json_keys(answer: str, keys: list[str]) -> Grade:
    try:
        data = json.loads(answer)
    except json.JSONDecodeError:
        return Grade("json_keys", False, "not valid JSON")
    missing = [k for k in keys if k not in data]
    return Grade("json_keys", not missing, f"missing keys {missing}" if missing else "valid")


def state_matches(state: dict, key: str, expected: list[dict]) -> Grade:
    """Each expected item must match one actual item; 'max_x' means actual x <= value."""
    actual = state.get(key, [])

    def fits(item: dict, want: dict) -> bool:
        for field, value in want.items():
            if field.startswith("max_"):
                if float(item.get(field[4:], 0)) > value:
                    return False
            elif item.get(field) != value:
                return False
        return True

    unmatched = [w for w in expected if not any(fits(a, w) for a in actual)]
    if unmatched or len(actual) != len(expected):
        return Grade(key, False, f"expected {expected}, found {actual}")
    return Grade(key, True, f"{len(actual)} as expected")


CHECKS = {
    "contains_any": lambda out, v: contains_any(out.answer, v),
    "contains_all": lambda out, v: contains_all(out.answer, v),
    "not_contains": lambda out, v: not_contains(out.answer, v),
    "tools": lambda out, v: tools_called(out.steps, v),
    "no_tools": lambda out, v: tools_not_called(out.steps, v),
    "json_keys": lambda out, v: json_keys(out.answer, v),
}
NOT_CODE = {"rubric"}


def grade(case: Case, output: Output) -> list[Grade]:
    """Run every code check named in case.expect; keys found in output.state check the state."""
    grades = []
    for key, value in case.expect.items():
        if key in CHECKS:
            grades.append(CHECKS[key](output, value))
        elif key in output.state:
            grades.append(state_matches(output.state, key, value))
        elif key not in NOT_CODE:
            grades.append(Grade(key, False, f"no grader for {key!r}"))
    return grades
