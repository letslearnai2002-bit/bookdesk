import importlib.util
import json

from evalkit.target import Grade

spec = importlib.util.spec_from_file_location("daily", "scripts/daily_check.py")
daily = importlib.util.module_from_spec(spec)
spec.loader.exec_module(daily)

LIMITS = {"min_pass": 0.8, "max_cost": 0.01, "max_seconds": 20}


def conv(i, seconds=2.0, tokens=1000):
    return {"trace_id": f"t{i:08d}", "question": f"q{i}", "answer": "a", "tools": [],
            "seconds": seconds, "input_tokens": tokens, "output_tokens": 100,
            "model": "gemini-3.8-flash", "cost": None}  # fmt: skip


def judge_says(passed):
    return lambda prompt: json.dumps({"verdict": "pass" if passed else "fail", "reason": "r"})


def test_healthy_day_has_no_alerts():
    stats, graded, alerts = daily.check([conv(i) for i in range(10)], 5, LIMITS,
                                        complete=judge_says(True), cache_dir=None)  # fmt: skip
    assert stats["judged"] == 5 and stats["passed"] == 5 and alerts == []
    assert round(stats["cost_each"], 5) == round((1000 * 1.5 + 100 * 7.5) / 1e6, 5)


def test_bad_quality_slow_and_costly_days_all_alert():
    many = [conv(i, seconds=40, tokens=20_000) for i in range(20)]
    _, _, alerts = daily.check(many, 20, LIMITS, complete=judge_says(False), cache_dir=None)
    assert len(alerts) == 3
    assert "clearly below" in alerts[0] and "per conversation" in alerts[1] and "5%" in alerts[2]


def test_report_lists_failures_as_case_candidates():
    stats = {"conversations": 3, "judged": 1, "passed": 0, "range": (0.0, 0.79),
             "cost_each": None, "unpriced": 3, "p95_seconds": 3.0}  # fmt: skip
    text = daily.page(stats, [(conv(7), Grade("judge", False, "made up a date"))], [], 24)
    assert "Cost per conversation: unknown (3 with no price)" in text
    assert "made up a date" in text and "q7" in text


def test_the_judge_sees_the_tool_results():
    c = conv(1) | {"tools": [{"name": "order_details", "result": '{"eta": null}'}]}
    assert 'order_details: {"eta": null}' in daily.with_evidence(c)
