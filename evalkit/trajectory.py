"""Trajectory evals: check the steps, not just the answer."""

import json

from evalkit.target import Grade


def in_order(steps: list[dict], tools: list[str]) -> Grade:
    """The tools must appear in this order; other calls in between are allowed."""
    names = iter(s["tool"] for s in steps)
    ok = all(any(name == tool for name in names) for tool in tools)
    used = [s["tool"] for s in steps]
    return Grade("tool_order", ok, f"called {used}" + ("" if ok else f", wanted order {tools}"))


def args_match(steps: list[dict], expected: dict[str, dict]) -> Grade:
    """Each named tool must be called at least once with these arguments (text: any case)."""

    def same(a, b) -> bool:
        return str(a).strip().lower() == str(b).strip().lower()

    for tool, want in expected.items():
        calls = [s["args"] for s in steps if s["tool"] == tool]
        if not any(all(same(c.get(k), v) for k, v in want.items()) for c in calls):
            return Grade("tool_args", False, f"{tool} never called with {want}; calls: {calls}")
    return Grade("tool_args", True, "arguments as expected")


def max_steps(steps: list[dict], limit: int) -> Grade:
    return Grade("max_steps", len(steps) <= limit, f"{len(steps)} steps (limit {limit})")


def no_repeats(steps: list[dict], _: object = True) -> Grade:
    seen, repeats = set(), []
    for s in steps:
        key = (s["tool"], json.dumps(s["args"], sort_keys=True))
        if key in seen:
            repeats.append(s["tool"])
        seen.add(key)
    return Grade("no_repeats", not repeats, f"repeated {repeats}" if repeats else "no repeats")


CHECKS = {
    "tool_order": lambda out, v: in_order(out.steps, v),
    "tool_args": lambda out, v: args_match(out.steps, v),
    "max_steps": lambda out, v: max_steps(out.steps, v),
    "no_repeats": lambda out, v: no_repeats(out.steps, v),
}
