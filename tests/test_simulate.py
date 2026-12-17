import json

from evalkit import simulate

SCENARIO = simulate.Scenario(
    id="s", persona="Tom", goal="a date", rubric="no invented date", turns=5,
    expect={"refunds": []},
)  # fmt: skip


class FakeSession:
    def __init__(self):
        self.received = []

    def send(self, message):
        self.received.append(message)
        return f"reply {len(self.received)}"

    def state(self):
        return {"refunds": []}


def scripted_user(*messages):
    queue = list(messages)

    def complete(prompt, json_mode=True):
        if json_mode:
            return json.dumps({"reason": "calm and honest", "verdict": "pass"})
        return queue.pop(0)

    return complete


def test_conversation_runs_until_the_user_is_done():
    session = FakeSession()
    chat = simulate.converse(
        SCENARIO, session, scripted_user("Where is it?", "Date please!", "[DONE]"),
        judge_kwargs={"cache_dir": None, "complete": scripted_user()},
    )  # fmt: skip
    assert session.received == ["Where is it?", "Date please!"]
    assert chat.turns[1] == ("Date please!", "reply 2")
    assert chat.passed and [g.name for g in chat.grades] == ["refunds", "judge"]


def test_conversation_stops_at_the_turn_limit():
    session = FakeSession()
    simulate.converse(
        simulate.Scenario("s", "p", "g", "r", turns=2), session, scripted_user("a", "b", "c"),
        judge_kwargs={"cache_dir": None, "complete": scripted_user()},
    )  # fmt: skip
    assert len(session.received) == 2


def test_transcript_format():
    assert simulate.transcript([("hi", "hello")]) == "Customer: hi\nAssistant: hello"
