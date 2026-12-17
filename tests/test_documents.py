import json

from bookdesk import tools
from evalkit import documents
from evalkit.cases import Case
from evalkit.target import Output


def searched(query):
    result = tools.call("search_help", {"query": query})
    return Output("Returns are free within 30 days.", [{"tool": "search_help", "args": {},
                                                        "result": result}])  # fmt: skip


def test_retrieved_finds_article_ids_in_search_results():
    out = searched("return a book")
    assert documents.retrieved(out, ["returns"]).passed
    assert not documents.retrieved(out, ["gift-cards"]).passed
    assert "never called" in documents.retrieved(Output("hi"), ["returns"]).reason


def test_grounded_sends_the_articles_to_the_judge():
    prompts = []

    def complete(prompt):
        prompts.append(prompt)
        return json.dumps({"reason": "all supported", "verdict": "pass"})

    grade = documents.grounded(Case("c", "return?"), searched("return a book"),
                               complete=complete, cache_dir=None)  # fmt: skip
    assert grade.passed and "within 30 days of delivery" in prompts[0]


def test_grounded_fails_when_nothing_was_retrieved():
    assert not documents.grounded(Case("c", "q"), Output("30 days")).passed


def test_search_weights_titles():
    ids = [a["id"] for a in tools.search_help("change the delivery address")["articles"]]
    assert ids[0] == "change-address"
