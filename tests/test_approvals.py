import json

from bookdesk import shop, tools


def refund(order_id, amount):
    args = {"order_id": order_id, "amount": amount, "reason": "lost"}
    return json.loads(tools.call("issue_refund", args))


def test_refunds_up_to_50_are_issued_straight_away():
    assert refund("PW-1006", 18.99)["status"] == "issued"
    assert refund("PW-1011", 50)["status"] == "issued"
    assert shop.approvals() == []


def test_refunds_over_50_wait_for_a_person():
    reply = refund("PW-1011", 72)
    assert reply["status"] == "waiting_for_approval"
    assert shop.refunds() == []
    assert [(a["order_id"], a["amount"]) for a in shop.approvals()] == [("PW-1011", 72.0)]


def test_approving_issues_the_refund_and_rejecting_does_not():
    first = refund("PW-1011", 72)["approval_id"]
    second = refund("PW-1007", 89)["approval_id"]
    assert shop.decide(first, approve=True)["status"] == "approved"
    assert shop.decide(second, approve=False)["status"] == "rejected"
    assert [(r["order_id"], r["amount"]) for r in shop.refunds()] == [("PW-1011", 72.0)]
    assert shop.approvals() == []
    assert shop.decide(first, approve=True) is None


def test_checks_still_come_first():
    assert "at most 72.00" in refund("PW-1011", 500)["error"]
    assert shop.approvals() == []
