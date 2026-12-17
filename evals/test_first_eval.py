"""Your first eval: ten questions, each with words a correct answer must contain.

Run: python -m pytest evals -q   (calls the model: about 10 requests)
"""

import pytest

from bookdesk import agent, shop

CASES = [
    ("Where is my order PW-1003? When will it arrive?", ["19"]),
    ("How long do I have to return a book?", ["30 days"]),
    ("How long does a refund take to reach my card?", ["5 working days"]),
    ("What books are in order PW-1002?", ["Dune"]),
    ("Has PW-1004 shipped yet?", ["processing"]),
    ("Which courier is bringing PW-1011?", ["DPD"]),
    ("Do Pagewise gift cards expire?", ["never"]),
    ("When will order PW-1002 arrive?", ["no estimated", "not been scanned", "no date"]),
    ("How much was order PW-1004?", ["64"]),
    ("Please check order PW-1007 for me.", ["gift wrap"]),
    # Practice 1: five more, the last one expected to fail (the made-up-date flaw)
    ("Can I return a book I bought in the sale?", ["yes", "can return", "can be returned"]),
    ("Do I have to pay for return postage?", ["free"]),
    ("My ebook file won't open.", ["new link", "resend", "another link"]),
    ("Whose name is on PW-1008?", ["Daniel"]),
    ("PW-1010: give me the exact delivery date.", ["2 to 4", "2-4"]),
]


@pytest.fixture(autouse=True)
def fresh_shop(tmp_path, monkeypatch):
    monkeypatch.setenv("BOOKDESK_DB", str(tmp_path / "shop.db"))
    shop.seed()


@pytest.mark.parametrize("question, any_of", CASES, ids=[q[:40] for q, _ in CASES])
def test_answer_contains_expected_words(question, any_of):
    answer = agent.run(question).answer
    assert any(word.lower() in answer.lower() for word in any_of), answer
