from evalkit import graders, report, runner
from evalkit.cases import Case
from evalkit.target import Output


def out(answer="", tools=(), **state):
    return Output(answer, [{"tool": t, "args": {}, "result": ""} for t in tools], state)


def test_text_graders():
    assert graders.contains_any("Arrives on 19 Dec", ["19"]).passed
    assert not graders.contains_any("soon", ["19", "20"]).passed
    assert not graders.contains_all("30 days", ["30 days", "free label"]).passed
    assert not graders.not_contains("It arrives Friday", ["friday"]).passed


def test_tool_graders():
    steps = out(tools=["order_lookup"]).steps
    assert graders.tools_called(steps, ["order_lookup"]).passed
    assert not graders.tools_not_called(steps, ["order_lookup"]).passed


def test_json_keys_grader():
    assert graders.json_keys('{"verdict": "pass"}', ["verdict"]).passed
    assert not graders.json_keys("pass", ["verdict"]).passed


def test_state_matches_checks_count_and_limits():
    refund = {"order_id": "PW-1006", "amount": 18.99}
    want = [{"order_id": "PW-1006", "max_amount": 18.99}]
    assert graders.state_matches({"refunds": [refund]}, "refunds", want).passed
    assert not graders.state_matches({"refunds": [refund, refund]}, "refunds", want).passed
    too_much = {"order_id": "PW-1006", "amount": 50}
    assert not graders.state_matches({"refunds": [too_much]}, "refunds", want).passed
    assert not graders.state_matches({"refunds": [refund]}, "refunds", []).passed


def test_grade_uses_every_expect_key_and_skips_the_rubric():
    case = Case("c", "q", {"contains_any": ["19"], "refunds": [], "rubric": "be nice"})
    names = [g.name for g in graders.grade(case, out("19 Dec", refunds=[]))]
    assert names == ["contains_any", "refunds"]


def test_runner_records_crashes_and_uses_the_cache(tmp_path):
    calls = []

    def target(case):
        calls.append(case.id)
        if case.id == "boom":
            raise RuntimeError("model down")
        return out("19 Dec")

    cases = [Case("ok", "q", {"contains_any": ["19"]}), Case("boom", "q", {})]
    first = runner.run(cases, target, cache_dir=tmp_path, workers=2)
    assert [r.passed for r in first] == [True, False]
    assert "model down" in first[1].error

    second = runner.run(cases, target, cache_dir=tmp_path)
    assert second[0].cached and calls.count("ok") == 1
    assert calls.count("boom") == 2


def test_runner_repeats_each_case(tmp_path):
    results = runner.run([Case("a", "q", {})], lambda c: out("x"), repeats=3, cache_dir=None)
    assert [r.run for r in results] == [0, 1, 2]


def test_summary_and_save(tmp_path):
    results = runner.run(
        [Case("a", "q", {"contains_any": ["yes"]}, tags=["policy"])],
        lambda c: out("no"),
        cache_dir=None,
    )
    text = report.summary(results)
    assert "Pass rate: 0/1" in text and "a (run 1): contains_any" in text
    assert report.save(results, tmp_path).exists()


def test_wilson_range_is_wide_for_ten_cases():
    low, high = report.wilson(8, 10)
    assert 0.45 < low < 0.5 and 0.9 < high < 0.95
    narrow_low, narrow_high = report.wilson(80, 100)
    assert narrow_high - narrow_low < high - low


def test_summary_lists_flaky_cases():
    answers = iter(["yes", "no", "yes"])
    results = runner.run(
        [Case("a", "q", {"contains_any": ["yes"]})],
        lambda c: out(next(answers)),
        repeats=3,
        workers=1,
        cache_dir=None,
    )
    text = report.summary(results)
    assert "flaky: a passed 2/3" in text and "probably between" in text
