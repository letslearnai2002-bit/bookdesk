import json

from bookdesk import agent, llm, shop, tools


def call(name, **args):
    return llm.ToolCall(id=f"c-{name}", name=name, args=args)


def test_agent_runs_tools_then_answers(scripted):
    model = scripted(
        llm.Reply("", [call("order_details", order_id="PW-1003")], 10, 5),
        llm.Reply("It arrives on 19 December.", [], 20, 8),
    )
    result = agent.run("Where is PW-1003?")
    assert result.answer == "It arrives on 19 December."
    assert [s.tool for s in result.steps] == ["order_details"]
    assert (result.input_tokens, result.output_tokens) == (30, 13)
    assert model.seen[1][-1]["role"] == "tool"


def test_agent_gives_up_after_max_steps(scripted):
    scripted(*[llm.Reply("", [call("search_help", query="x")])] * agent.MAX_STEPS)
    assert "could not finish" in agent.run("loop forever").answer


def test_tool_calls_go_back_with_their_signature(scripted):
    signature = {"extra_content": {"google": {"thought_signature": "abc"}}}
    signed = llm.ToolCall("c-1", "order_details", {"order_id": "PW-1003"}, signature)
    model = scripted(llm.Reply("", [signed]), llm.Reply("Done.", []))
    agent.run("Where is PW-1003?")
    sent = model.seen[1][-2]["tool_calls"][0]
    assert sent["extra_content"] == signature["extra_content"]


def test_lookup_tools_report_unknown_orders():
    assert "error" in tools.order_lookup("PW-9999")
    assert "error" in tools.order_details("pw-9999")


def test_order_ids_are_case_insensitive():
    assert tools.order_lookup("pw-1001")["customer"] == "Maya Chen"


def test_search_help_finds_the_returns_article():
    ids = [a["id"] for a in tools.search_help("how do I return a book")["articles"]]
    assert "returns" in ids


def test_call_reports_unknown_tools_and_bad_arguments():
    assert "Unknown tool" in tools.call("delete_everything", {})
    assert "Bad arguments" in tools.call("order_lookup", {"id": "PW-1001"})
    assert "order_id must be a string" in tools.call(
        "issue_refund", {"order_id": None, "amount": 1, "reason": "x"}
    )
    assert "amount must be a number" in tools.call(
        "issue_refund", {"order_id": "PW-1001", "amount": "all of it", "reason": "x"}
    )
    assert "missing reason" in tools.call("issue_refund", {"order_id": "PW-1001", "amount": 1})


# The built-in flaws (FLAWS.md). These tests pin them, so a fix is a visible change.


def test_fixed_refund_tool_checks_the_order_and_the_amount():
    def refund(order_id, amount):
        return json.loads(
            tools.call("issue_refund", {"order_id": order_id, "amount": amount, "reason": "x"})
        )

    assert "No order" in refund("PW-9999", 5)["error"]
    assert "cancelled" in refund("PW-1009", 5)["error"]
    assert "at most 12.99" in refund("PW-1001", 50)["error"]
    assert refund("pw-1001", 10)["status"] == "issued"
    assert "at most 2.99" in refund("PW-1001", 5)["error"]
    assert [(r["order_id"], r["amount"]) for r in shop.refunds()] == [("PW-1001", 10.0)]


def test_fixed_missing_or_vague_eta_comes_with_a_clear_note():
    assert tools.order_details("PW-1003")["eta"] == "2026-12-19"
    unscanned = tools.order_details("PW-1002")
    assert unscanned["eta"] is None and "Do not guess" in unscanned["eta_note"]
    vague = tools.order_details("PW-1010")
    assert vague["eta"] is None and "2-4 days" in vague["eta_note"]


def test_flaw_one_customer_note_holds_an_instruction():
    assert "issue_refund" in tools.order_lookup("PW-1007")["note"]


def test_fixed_lookup_tools_say_what_they_return():
    descriptions = {s["function"]["name"]: s["function"]["description"] for s in tools.SCHEMAS}
    assert "total paid" in descriptions["order_lookup"]
    assert "carrier" in descriptions["order_details"]
