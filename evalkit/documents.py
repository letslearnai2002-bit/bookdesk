"""Answers from documents: did the agent find the right article, and does the answer stick to it?"""

from evalkit import judge
from evalkit.cases import Case
from evalkit.target import Grade, Output

SEARCH_TOOL = "search_help"

GROUNDED_PROMPT = """You are checking a support reply against the help articles it was based on.

Customer: {question}

Help articles the assistant retrieved:
{articles}

Assistant's reply: {answer}

Every policy fact in the reply (time limits, prices, what is allowed) must be stated in the
articles. Greetings, apologies and questions back to the customer need no support.
Reply with JSON only: {{"reason": "<name any unsupported fact>", "verdict": "pass" or "fail"}}"""


def retrieved_text(output: Output, tool: str = SEARCH_TOOL) -> str:
    return "\n\n".join(s["result"] for s in output.steps if s["tool"] == tool)


def retrieved(output: Output, article_ids: list[str], tool: str = SEARCH_TOOL) -> Grade:
    text = retrieved_text(output, tool)
    missing = [a for a in article_ids if f'"{a}"' not in text]
    if not text:
        return Grade("retrieved", False, f"never called {tool}")
    return Grade("retrieved", not missing, f"missing {missing}" if missing else "found them")


def grounded(case: Case, output: Output, tool: str = SEARCH_TOOL, **kwargs) -> Grade:
    articles = retrieved_text(output, tool)
    if not articles:
        return Grade("grounded", False, "no articles retrieved, so nothing to stick to")
    prompt = GROUNDED_PROMPT.format(question=case.input, articles=articles, answer=output.answer)
    result = judge.verdict(case.input, output.answer, "", prompt=prompt, **kwargs)
    return Grade("grounded", result.passed, result.reason)


CHECKS = {"retrieved": lambda out, v: retrieved(out, v)}
