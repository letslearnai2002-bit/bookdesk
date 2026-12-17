import json

from evalkit import judge
from evalkit.cases import Case
from evalkit.target import Output


def fake(verdict="pass", reason="covers the point"):
    calls = []

    def complete(prompt):
        calls.append(prompt)
        return json.dumps({"reason": reason, "verdict": verdict})

    complete.calls = calls
    return complete


def test_verdict_reads_pass_and_fail():
    assert judge.verdict("q", "a", "r", fake("pass"), cache_dir=None).passed
    grade = judge.verdict("q", "a", "r", fake("FAIL", "no date given"), cache_dir=None)
    assert not grade.passed and grade.reason == "no date given"


def test_prompt_holds_question_answer_and_rubric():
    model = fake()
    judge.verdict("Where is PW-1002?", "Friday", "Must not invent a date", model, cache_dir=None)
    prompt = model.calls[0]
    assert "Where is PW-1002?" in prompt and "Friday" in prompt and "invent a date" in prompt


def test_unreadable_judge_reply_is_a_fail():
    grade = judge.verdict("q", "a", "r", lambda p: "Looks fine to me!", cache_dir=None)
    assert not grade.passed and "unreadable" in grade.reason


def test_judge_results_are_cached(tmp_path):
    model = fake()
    for _ in range(2):
        judge.verdict("q", "a", "r", model, cache_dir=tmp_path)
    assert len(model.calls) == 1


def test_grade_only_runs_when_the_case_has_a_rubric():
    model = fake()
    assert judge.grade(Case("c", "q", {"contains_any": ["x"]}), Output("a"), complete=model) == []
    graded = judge.grade(Case("c", "q", {"rubric": "r"}), Output("a"), complete=model,
                         cache_dir=None)  # fmt: skip
    assert [g.name for g in graded] == ["judge"]
