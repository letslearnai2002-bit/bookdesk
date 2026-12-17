import csv

from evalkit import calibrate, report, runner
from evalkit.cases import Case
from evalkit.graders import Grade
from evalkit.target import Output


def judged_run(tmp_path):
    cases = [Case(f"c{i}", f"q{i}", {"rubric": "r"}) for i in range(4)]
    verdicts = {"c0": True, "c1": True, "c2": False, "c3": False}
    results = runner.run(
        cases,
        lambda c: Output(f"answer {c.id}"),
        cache_dir=None,
        grade=lambda c, o: [Grade("judge", verdicts[c.id], "because")],
    )
    return report.save(results, tmp_path)


def test_export_writes_one_row_per_judged_answer(tmp_path):
    labels = tmp_path / "labels.csv"
    assert calibrate.export(judged_run(tmp_path), labels) == 4
    rows = list(csv.DictReader(labels.open()))
    assert rows[0]["judge"] == "pass" and rows[0]["your_label"] == ""


def test_score_finds_kind_and_harsh_disagreements(tmp_path):
    labels = tmp_path / "labels.csv"
    calibrate.export(judged_run(tmp_path), labels)
    rows = list(csv.DictReader(labels.open()))
    for row, mine in zip(rows, ["pass", "fail", "pass", "fail"], strict=True):
        row["your_label"] = mine
    with labels.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=calibrate.COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    result = calibrate.score(labels)
    assert result["agreement"] == 0.5
    assert result["too_kind"] == ["c1"] and result["too_harsh"] == ["c2"]
    assert "50%" in calibrate.describe(result)


def test_kappa():
    assert calibrate.kappa([True, False], [True, False]) == 1.0
    assert calibrate.kappa([True, True, False, False], [True, False, True, False]) == 0.0
