"""evalkit on a second agent, in three steps.

1. Write a function from a Case to an Output that runs the agent on case.input.
2. Copy what the agent did into the Output: the answer, each tool call as a step, and anything
   you want to check afterwards (here, the new bookings) as state.
3. Write cases for it (datasets/roombot.jsonl) and run:
       python -m evalkit run datasets/roombot.jsonl --target evals.roombot_target:run
"""

from pydantic_ai.messages import ToolCallPart, ToolReturnPart

import roombot
from evalkit.cases import Case
from evalkit.target import Output


def run(case: Case, llm=None) -> Output:
    office = roombot.Office()
    already = len(office.bookings)
    result = roombot.build(llm).run_sync(case.input, deps=office)

    calls, returns = {}, {}
    for message in result.all_messages():
        for part in message.parts:
            if isinstance(part, ToolCallPart):
                calls[part.tool_call_id] = part
            elif isinstance(part, ToolReturnPart):
                returns[part.tool_call_id] = str(part.content)
    steps = [{"tool": c.tool_name, "args": c.args_as_dict(), "result": returns.get(i, "")}
             for i, c in calls.items()]  # fmt: skip

    usage = result.usage
    return Output(
        answer=result.output,
        steps=steps,
        state={"bookings": office.bookings[already:]},
        input_tokens=usage.input_tokens or 0,
        output_tokens=usage.output_tokens or 0,
        model=result.response.model_name or "",
    )
