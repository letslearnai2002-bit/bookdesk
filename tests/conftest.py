import pytest

from bookdesk import llm, shop


@pytest.fixture(autouse=True)
def fresh_shop(tmp_path, monkeypatch):
    monkeypatch.setenv("BOOKDESK_DB", str(tmp_path / "shop.db"))
    shop.seed()


class ScriptedModel:
    """Stands in for the real model: returns the replies it is given, in order."""

    def __init__(self, replies: list[llm.Reply]):
        self.replies = list(replies)
        self.seen: list[list[dict]] = []

    def __call__(self, messages, tools=None, role="agent"):
        self.seen.append(list(messages))
        return self.replies.pop(0)


@pytest.fixture
def scripted(monkeypatch):
    def install(*replies: llm.Reply) -> ScriptedModel:
        model = ScriptedModel(list(replies))
        monkeypatch.setattr(llm, "chat", model)
        return model

    return install
