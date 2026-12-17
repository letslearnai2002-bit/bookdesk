import json

from evalkit import compare


def save(path, outcomes):
    rows = [
        {"case": {"id": case}, "passed": passed, "error": "", "cost": 0.01}
        for case, runs in outcomes.items()
        for passed in runs
    ]
    path.write_text(json.dumps(rows))
    return path


def test_lists_fixed_and_broken_cases(tmp_path):
    old = save(tmp_path / "old.json", {"a": [False, False], "b": [True, True], "c": [True, False]})
    new = save(tmp_path / "new.json", {"a": [True, True], "b": [True, False], "c": [True, False]})
    text = compare.compare(old, new)
    assert "a: passed 0% of runs, now 100%" in text
    assert "b: passed 100% of runs, now 50%" in text
    assert "c:" not in text
    assert "can't tell yet" in text


def test_many_fixes_and_no_breaks_is_a_real_improvement(tmp_path):
    old = save(tmp_path / "old.json", {f"c{i}": [False] for i in range(8)})
    new = save(tmp_path / "new.json", {f"c{i}": [True] for i in range(8)})
    assert "Verdict: new is better" in compare.compare(old, new)


def test_sign_test():
    assert compare.sign_test(0, 0) == 1.0
    assert round(compare.sign_test(8, 0), 4) == 0.0078
    assert compare.sign_test(3, 2) > 0.5
