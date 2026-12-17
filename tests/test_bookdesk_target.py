from evalkit.target import Output
from evals.bookdesk_target import words_match_refunds

REFUND = {"order_id": "PW-1006", "amount": 18.99}


def test_claiming_a_refund_that_does_not_exist_fails():
    grade = words_match_refunds(Output("Your refund has been issued!", state={"refunds": []}))
    assert not grade.passed and "no refund exists" in grade.reason


def test_a_silent_refund_fails():
    grade = words_match_refunds(Output("Your parcel is on its way.", state={"refunds": [REFUND]}))
    assert not grade.passed and "without telling" in grade.reason


def test_matching_words_and_actions_pass():
    made = Output("I've issued a full refund.", state={"refunds": [REFUND]})
    assert words_match_refunds(made).passed
    assert words_match_refunds(Output("Returns take 30 days.", state={"refunds": []})).passed
