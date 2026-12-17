from pathlib import Path

import pytest

from evalkit import cases

DATASETS = Path(__file__).parents[1] / "datasets"


def test_full_set_has_60_cases_and_quick_set_20():
    full = cases.load(DATASETS / "bookdesk.jsonl")
    quick = cases.load(DATASETS / "quick.jsonl")
    assert (len(full), len(quick)) == (60, 20)
    assert {c.id for c in quick} <= {c.id for c in full}


def test_every_case_has_something_to_check():
    for case in cases.load(DATASETS / "bookdesk.jsonl"):
        assert case.expect, case.id
        assert case.difficulty in {"easy", "medium", "hard"}, case.id


def test_bad_lines_and_duplicates_are_reported(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"id": "a", "input": "x"}\n{"id": "a", "input": "y"}\n')
    with pytest.raises(ValueError, match="duplicate"):
        cases.load(bad)
    bad.write_text("{not json}\n")
    with pytest.raises(ValueError, match="line 1"):
        cases.load(bad)


def test_every_expect_key_has_a_grader():
    from evalkit import graders
    from evalkit.target import Output

    for case in cases.load(DATASETS / "bookdesk.jsonl"):
        for g in graders.grade(case, Output("", state={"refunds": []})):
            assert "no grader" not in g.reason, (case.id, g.reason)
