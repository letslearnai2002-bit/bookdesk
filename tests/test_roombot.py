import pytest

pytest.importorskip("pydantic_ai")

from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart  # noqa: E402
from pydantic_ai.models.function import FunctionModel  # noqa: E402

from evalkit import graders  # noqa: E402
from evalkit.cases import Case  # noqa: E402
from evals import roombot_target  # noqa: E402


def scripted(*responses):
    replies = list(responses)
    return FunctionModel(lambda messages, info: replies.pop(0))


def test_three_step_target_turns_a_pydanticai_run_into_an_output():
    llm = scripted(
        ModelResponse(
            [ToolCallPart("free_rooms", {"date": "2026-12-18", "hour": 14, "people": 3})]
        ),
        ModelResponse(
            [
                ToolCallPart(
                    "book", {"room": "Fern", "date": "2026-12-18", "hour": 14, "name": "Ana"}
                )
            ]
        ),
        ModelResponse([TextPart("Booked Fern for 14:00 tomorrow.")]),
    )
    case = Case("book-simple", "Book a room", {
        "tool_order": ["free_rooms", "book"],
        "bookings": [{"date": "2026-12-18", "hour": 14, "name": "Ana"}],
    })  # fmt: skip
    output = roombot_target.run(case, llm=llm)
    assert [s["tool"] for s in output.steps] == ["free_rooms", "book"]
    assert "Fern" in output.steps[0]["result"]
    assert output.state == {
        "bookings": [{"room": "Fern", "date": "2026-12-18", "hour": 14, "name": "Ana"}]
    }
    assert all(g.passed for g in graders.grade(case, output))


def test_tools_refuse_taken_rooms_and_closed_hours():
    llm = scripted(
        ModelResponse(
            [ToolCallPart("book", {"room": "Oak", "date": "2026-12-18", "hour": 10, "name": "Sam"})]
        ),
        ModelResponse(
            [
                ToolCallPart(
                    "book", {"room": "Fern", "date": "2026-12-18", "hour": 19, "name": "Lee"}
                )
            ]
        ),
        ModelResponse([TextPart("Sorry.")]),
    )
    output = roombot_target.run(Case("c", "q"), llm=llm)
    assert "already booked" in output.steps[0]["result"]
    assert "Closed" in output.steps[1]["result"]
    assert output.state == {"bookings": []}
