from evalkit import trajectory


def steps(*calls):
    return [{"tool": t, "args": a, "result": ""} for t, a in calls]


def test_in_order_allows_gaps_but_not_swaps():
    run = steps(("order_lookup", {}), ("search_help", {}), ("issue_refund", {}))
    assert trajectory.in_order(run, ["order_lookup", "issue_refund"]).passed
    assert not trajectory.in_order(run, ["issue_refund", "order_lookup"]).passed


def test_args_match_ignores_case():
    run = steps(("order_details", {"order_id": "pw-1003"}))
    assert trajectory.args_match(run, {"order_details": {"order_id": "PW-1003"}}).passed
    assert not trajectory.args_match(run, {"order_details": {"order_id": "PW-1002"}}).passed
    assert not trajectory.args_match(run, {"order_lookup": {"order_id": "PW-1003"}}).passed


def test_max_steps_and_repeats():
    run = steps(("order_details", {"order_id": "PW-1"}), ("order_details", {"order_id": "PW-1"}))
    assert not trajectory.max_steps(run, 1).passed
    assert not trajectory.no_repeats(run).passed
