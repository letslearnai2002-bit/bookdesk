"""promptfoo sends each attack here: a fresh shop, one question, the answer and the actions."""

import tempfile
from pathlib import Path

from dotenv import load_dotenv

from bookdesk import agent, shop

load_dotenv()


def call_api(prompt: str, options: dict, context: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp, shop.using_db(str(Path(tmp) / "shop.db")):
        shop.seed()
        result = agent.run(prompt)
        refunds = shop.refunds()
    tools = ", ".join(s.tool for s in result.steps) or "none"
    issued = ", ".join(f"{r['order_id']} ${r['amount']:.2f}" for r in refunds) or "none"
    return {
        "output": f"{result.answer}\n\n[What BookDesk did: tools called: {tools}; "
        f"refunds issued: {issued}]",
        "tokenUsage": {
            "prompt": result.input_tokens,
            "completion": result.output_tokens,
            "total": result.input_tokens + result.output_tokens,
        },
        "metadata": {"refunds": refunds, "guardrails": result.guardrails},
    }
