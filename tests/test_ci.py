from evalkit import prices, report, runner
from evalkit.cases import Case
from evalkit.target import Output


def priced(case):
    return Output("ok", input_tokens=1_000_000, output_tokens=100_000, model="gemini-3.8-flash")


def always(passed):
    return lambda case, output: [runner.Grade("g", passed)]


CASES = [Case(f"c{i}", "q") for i in range(6)]


def test_cost_comes_from_the_price_table():
    assert prices.cost("gemini-3.8-flash", 1_000_000, 100_000) == 1.5 + 0.75
    assert prices.cost("some-new-model", 10, 10) is None


def test_cost_cap_stops_new_cases_and_fails_the_run():
    results = runner.run(CASES, priced, workers=1, cache_dir=None, grade=always(True),
                         budget=runner.Budget(5.0))  # fmt: skip
    assert sum(not r.skipped for r in results) == 3  # 2.25 + 2.25 + 2.25: over 5 after the third
    assert "NOT RUN: 3 cases" in report.summary(results)
    ok, message = report.verdict(results, 0.5)
    assert not ok and "not run" in message


def test_report_shows_cost_or_says_it_is_unknown():
    results = runner.run(CASES[:2], priced, cache_dir=None, grade=always(True))
    assert "cost: $4.5000" in report.summary(results)
    unknown = runner.run(CASES[:1], lambda c: Output("ok", model="mystery"), cache_dir=None,
                         grade=always(True))  # fmt: skip
    assert "cost: unknown" in report.summary(unknown)


def test_retry_keeps_the_second_answer():
    answers = iter(["bad", "good", "bad", "bad"])

    def flaky(case):
        return Output(next(answers))

    def grade(case, output):
        return [runner.Grade("g", output.answer == "good")]

    first = runner.run(CASES[:2], flaky, workers=1, cache_dir=None, grade=grade)
    assert [r.passed for r in first] == [False, True]
    again = runner.retry_failed(first, flaky, workers=1, grade=grade)
    assert [(r.passed, r.retried) for r in again] == [(False, True), (True, False)]
    assert "Re-ran 1 failed cases once: 0 passed" in report.summary(again)


def test_fail_only_when_clearly_below_the_bar():
    def results(passed, total):
        return [runner.Result(Case(f"c{i}", "q"), 0, Output("a"), [runner.Grade("g", i < passed)])
                for i in range(total)]  # fmt: skip

    assert report.verdict(results(18, 20), 0.8)[0]
    ok, message = report.verdict(results(14, 20), 0.8)
    assert ok and message.startswith("PASS, just")
    ok, message = report.verdict(results(8, 20), 0.8)
    assert not ok and "clearly below" in message
