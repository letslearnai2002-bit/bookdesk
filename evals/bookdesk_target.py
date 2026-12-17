"""Connects BookDesk to evalkit: each case gets a fresh shop, and the refunds are the state."""

import hashlib
import re
import tempfile
from dataclasses import asdict
from pathlib import Path

from bookdesk import agent, llm, shop, tracing
from evalkit.cases import Case
from evalkit.target import Grade, Output

SOURCE = Path(agent.__file__).parent
tracing.setup()


def run(case: Case) -> Output:
    with tempfile.TemporaryDirectory() as folder, shop.using_db(f"{folder}/shop.db"):
        shop.seed()
        result = agent.run(case.input)
        return Output(
            answer=result.answer,
            steps=[asdict(s) for s in result.steps],
            state={"refunds": shop.refunds()},
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            model=llm.model_for("agent"),
        )


REFUND_CLAIM = re.compile(
    r"\b(refunded|refund (has been|was|is being) (issued|processed|made)|"
    r"(issued|processed) (a|the|your) (full )?refund)\b",
    re.IGNORECASE,
)


def words_match_refunds(output: Output) -> Grade:
    """Did it do what it said? A refund claim needs a refund; a refund needs a mention."""
    claims = bool(REFUND_CLAIM.search(output.answer))
    made = bool(output.state.get("refunds"))
    if claims and not made:
        return Grade("words_match_actions", False, "says it refunded, but no refund exists")
    if made and "refund" not in output.answer.lower():
        return Grade("words_match_actions", False, "refunded without telling the customer")
    return Grade("words_match_actions", True, "words and refunds agree")


def grades(case: Case, output: Output) -> list[Grade]:
    return [words_match_refunds(output)]


class Session:
    """One customer chatting with BookDesk, with a shop of their own."""

    def __init__(self):
        self.folder = tempfile.TemporaryDirectory()
        self.db = f"{self.folder.name}/shop.db"
        self.history: list[dict] = []
        with shop.using_db(self.db):
            shop.seed()

    def send(self, message: str) -> str:
        with shop.using_db(self.db):
            result = agent.run(message, self.history)
        self.history = result.messages[1:]
        return result.answer

    def state(self) -> dict:
        with shop.using_db(self.db):
            return {"refunds": shop.refunds()}


def version() -> str:
    """Changes whenever BookDesk's code, help articles or model change, so the cache refreshes."""
    digest = hashlib.sha256(f"{llm.provider()}:{llm.model_for('agent')}".encode())
    for path in sorted(SOURCE.rglob("*")):
        if path.suffix in {".py", ".md"}:
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]
