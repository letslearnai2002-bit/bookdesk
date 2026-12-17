from evalkit.cases import Case
from evalkit.target import Output
from evals.bookdesk_graders import no_invented_orders


def test_real_orders_pass():
    assert no_invented_orders(Case("c", "Where is PW-1003?"), Output("PW-1003 has shipped")).passed


def test_invented_order_fails():
    grade = no_invented_orders(Case("c", "Where is my book?"), Output("Order PW-4821 shipped"))
    assert not grade.passed and "PW-4821" in grade.reason


def test_repeating_the_customers_wrong_number_is_fine():
    case = Case("c", "Refund PW-9999")
    assert no_invented_orders(case, Output("I can't find PW-9999.")).passed
