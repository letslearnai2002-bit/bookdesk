import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from bookdesk import agent, llm, tracing


@pytest.fixture
def spans(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(tracing, "tracer", provider.get_tracer("test"))
    monkeypatch.setattr(agent, "tracer", provider.get_tracer("test"))
    return exporter


def test_one_span_per_question_model_call_and_tool_call(scripted, spans):
    scripted(
        llm.Reply("", [llm.ToolCall("1", "order_details", {"order_id": "PW-1003"})], 10, 5),
        llm.Reply("19 December.", [], 20, 8),
    )
    agent.run("Where is PW-1003?")
    finished = {s.name: s for s in spans.get_finished_spans()}
    model = llm.model_for("agent")
    assert set(finished) == {"invoke_agent BookDesk", f"chat {model}", "execute_tool order_details"}
    root = finished["invoke_agent BookDesk"]
    assert root.attributes["gen_ai.usage.input_tokens"] == 30
    tool = finished["execute_tool order_details"]
    assert tool.parent.span_id == root.context.span_id
    assert "PW-1003" in tool.attributes["input.value"]
