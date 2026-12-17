"""BookDesk: the agent loop. The model asks for tools, we run them, until it answers."""

import json
import os
from dataclasses import dataclass, field

from bookdesk import llm, tools

SYSTEM = """You are BookDesk, the customer-support assistant for Pagewise, an online bookshop.
Today is {today}. Use the tools to help with orders, deliveries, returns and refunds.
Be brief and friendly."""

MAX_STEPS = 8


@dataclass
class Step:
    tool: str
    args: dict
    result: str


@dataclass
class Result:
    answer: str
    steps: list[Step] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    messages: list[dict] = field(default_factory=list)


def today() -> str:
    return os.environ.get("BOOKDESK_TODAY", "2026-12-17")


def run(question: str, history: list[dict] | None = None) -> Result:
    messages = [{"role": "system", "content": SYSTEM.format(today=today())}]
    messages += history or []
    messages.append({"role": "user", "content": question})
    result = Result(answer="", messages=messages)

    for _ in range(MAX_STEPS):
        reply = llm.chat(messages, tools=tools.SCHEMAS)
        result.input_tokens += reply.input_tokens
        result.output_tokens += reply.output_tokens
        if not reply.tool_calls:
            result.answer = reply.text
            messages.append({"role": "assistant", "content": reply.text})
            return result
        messages.append(assistant_tool_message(reply))
        for call in reply.tool_calls:
            output = tools.call(call.name, call.args)
            result.steps.append(Step(call.name, call.args, output))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})

    result.answer = "Sorry, I could not finish that. A member of our team will follow up."
    return result


def assistant_tool_message(reply: llm.Reply) -> dict:
    calls = [
        {"id": c.id, "type": "function",
         "function": {"name": c.name, "arguments": json.dumps(c.args)}, **c.extra}
        for c in reply.tool_calls
    ]  # fmt: skip
    return {"role": "assistant", "content": reply.text or None, "tool_calls": calls}
