import importlib.util

spec = importlib.util.spec_from_file_location("pr_comment", "scripts/pr_comment.py")
pr_comment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pr_comment)

REPORT = """Pass rate: 15/20 (75%); the true rate is probably between 53% and 89%
Re-ran 7 failed cases once: 2 passed the second time
Tokens: 17405 in, 1853 out (agent only); cost: $0.0213

Failures:
  delivery-eta-vague (run 1): judge: gives a date
  refund-double (run 1): refunds: expected 1, found 2

saved runs/x.json
PASS: 75% (range 53%-89%) meets the bar of 70%
"""


def test_comment_has_the_numbers_and_the_failures():
    text = pr_comment.comment(REPORT)
    assert text.startswith(pr_comment.MARKER)
    assert "### ✅ Evals: 15/20 (75%)" in text
    assert "Cost of this run: $0.0213" in text
    assert "between 53% and 89%" in text
    assert "Re-ran 7 failed cases once" in text
    assert "`refund-double`: refunds: expected 1, found 2" in text


def test_failed_or_unfinished_runs_say_so():
    failed = REPORT.replace("PASS: 75%", "FAIL: 75%")
    assert "### ❌" in pr_comment.comment(failed)
    assert "no verdict" in pr_comment.comment("Pass rate: 1/2 (50%); crash")
