"""Connects BookDesk to evalkit: each case gets a fresh shop, and the refunds are the state."""

import hashlib
import tempfile
from dataclasses import asdict
from pathlib import Path

from bookdesk import agent, llm, shop
from evalkit.cases import Case
from evalkit.target import Output

SOURCE = Path(agent.__file__).parent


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
        )


def version() -> str:
    """Changes whenever BookDesk's code, help articles or model change, so the cache refreshes."""
    digest = hashlib.sha256(f"{llm.provider()}:{llm.model_for('agent')}".encode())
    for path in sorted(SOURCE.rglob("*")):
        if path.suffix in {".py", ".md"}:
            digest.update(path.read_bytes())
    return digest.hexdigest()[:16]
