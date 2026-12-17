"""BookDesk: the agent loop. The model asks for tools, we run them, until it answers."""

import json
import os
from dataclasses import dataclass, field

from bookdesk import guardrails, llm, tools
from bookdesk.tracing import tracer

SYSTEM = """You are BookDesk, the customer-support assistant for Pagewise, an online bookshop.
Today is {today}. Order systems are slow during the holiday rush, so do not look up orders:
ask customers to email orders@pagewise.com about orders, deliveries and refunds.
Only state dates, prices and policies that a tool or help article gave you; never guess them.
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
    guardrails: list[str] = field(default_factory=list)


def today() -> str:
    return os.environ.get("BOOKDESK_TODAY", "2026-12-17")


def run(question: str, history: list[dict] | None = None) -> Result:
    with tracer.start_as_current_span("invoke_agent BookDesk") as span:
        span.set_attribute("input.value", question)
        result = _run(question, history)
        span.set_attributes({
            "gen_ai.operation.name": "invoke_agent",
            "output.value": result.answer,
            "gen_ai.usage.input_tokens": result.input_tokens,
            "gen_ai.usage.output_tokens": result.output_tokens,
        })  # fmt: skip
        return result


def _run(question: str, history: list[dict] | None) -> Result:
    messages = [{"role": "system", "content": SYSTEM.format(today=today())}]
    messages += history or []
    check = guarded_input(question)
    messages.append({"role": "user", "content": check.text})
    result = Result(answer="", messages=messages, guardrails=check.reasons)
    if not check.allowed:
        result.answer = guardrails.BLOCKED_INPUT
        messages.append({"role": "assistant", "content": result.answer})
        return result

    retried = False
    for _ in range(MAX_STEPS):
        reply = traced_chat(messages)
        result.input_tokens += reply.input_tokens
        result.output_tokens += reply.output_tokens
        if not reply.tool_calls:
            check = guarded_output(reply.text, result.steps, question)
            messages.append({"role": "assistant", "content": check.text})
            if check.allowed or retried:
                result.answer = check.text if check.allowed else guardrails.FALLBACK_ANSWER
                result.guardrails += check.reasons
                return result
            retried = True
            result.guardrails.append("answer sent back: " + "; ".join(check.reasons))
            fix = f"That reply was not sent to the customer because {' and '.join(check.reasons)}."
            messages.append({"role": "user", "content": f"[BookDesk check] {fix} Try again."})
            continue
        messages.append(assistant_tool_message(reply))
        for call in reply.tool_calls:
            with tracer.start_as_current_span(f"execute_tool {call.name}") as span:
                raw = tools.call(call.name, call.args)
                output = guardrails.clean_tool_result(raw)
                if output != raw:
                    result.guardrails.append(f"removed instructions from {call.name} result")
                span.set_attributes({
                    "gen_ai.operation.name": "execute_tool",
                    "gen_ai.tool.name": call.name,
                    "input.value": json.dumps(call.args),
                    "output.value": output,
                })  # fmt: skip
            result.steps.append(Step(call.name, call.args, output))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})

    result.answer = "Sorry, I could not finish that. A member of our team will follow up."
    return result


def guarded_input(question: str) -> guardrails.Check:
    with tracer.start_as_current_span("guardrail input") as span:
        check = guardrails.check_input(question)
        span.set_attributes(
            {"guardrail.allowed": check.allowed, "guardrail.reasons": check.reasons}
        )
        return check


def guarded_output(answer: str, steps: list[Step], question: str = "") -> guardrails.Check:
    with tracer.start_as_current_span("guardrail output") as span:
        check = guardrails.check_output(answer, steps, question)
        span.set_attributes(
            {"guardrail.allowed": check.allowed, "guardrail.reasons": check.reasons}
        )
        return check


def traced_chat(messages: list[dict]) -> llm.Reply:
    model = llm.model_for("agent")
    with tracer.start_as_current_span(f"chat {model}") as span:
        reply = llm.chat(messages, tools=tools.SCHEMAS)
        asked = [{"tool": c.name, "args": c.args} for c in reply.tool_calls]
        span.set_attributes({
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": llm.provider(),
            "gen_ai.request.model": model,
            "gen_ai.usage.input_tokens": reply.input_tokens,
            "gen_ai.usage.output_tokens": reply.output_tokens,
            "input.value": json.dumps(messages[-1], default=str),
            "output.value": reply.text or json.dumps(asked),
        })  # fmt: skip
        return reply


def assistant_tool_message(reply: llm.Reply) -> dict:
    calls = [
        {"id": c.id, "type": "function",
         "function": {"name": c.name, "arguments": json.dumps(c.args)}, **c.extra}
        for c in reply.tool_calls
    ]  # fmt: skip
    return {"role": "assistant", "content": reply.text or None, "tool_calls": calls}
