import json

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


def test_langfuse_exporter_uses_the_otel_endpoint_and_basic_auth(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-1")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-2")
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com/")
    endpoint, headers = tracing.langfuse_settings()
    assert endpoint == "https://cloud.langfuse.com/api/public/otel/v1/traces"
    assert headers["Authorization"] == "Basic cGstbGYtMTpzay1sZi0y"
    assert tracing.langfuse_exporter()._endpoint == endpoint


def test_file_mode_traces_become_draft_cases(scripted, tmp_path, monkeypatch):
    import importlib.util

    from opentelemetry.sdk.trace import TracerProvider

    path = tmp_path / "traces.jsonl"
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(tracing.FileExporter(str(path))))
    monkeypatch.setattr(agent, "tracer", provider.get_tracer("test"))
    scripted(
        llm.Reply("", [llm.ToolCall("1", "order_details", {"order_id": "PW-2000"})], 1, 1),
        llm.Reply("It arrives on Friday.", [], 1, 1),
        llm.Reply("Hello!", [], 1, 1),
    )
    agent.run("Where is PW-2000?")
    agent.run("Hi")

    spec = importlib.util.spec_from_file_location("t2c", "scripts/traces_to_cases.py")
    t2c = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t2c)
    conversations = t2c.from_file(str(path))
    assert [c["question"] for c in conversations] == ["Where is PW-2000?", "Hi"]

    out = tmp_path / "drafts.jsonl"
    assert t2c.main([str(path), "--out", str(out)]) == 0
    drafts = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(drafts) == 1
    assert drafts[0]["input"] == "Where is PW-2000?"
    assert drafts[0]["draft"]["why"] == "order_details returned an error"
    assert drafts[0]["expect"] == {}


def test_order_number_is_on_the_tool_span_and_the_question_span(scripted, spans):
    scripted(
        llm.Reply("", [llm.ToolCall("1", "order_details", {"order_id": "pw-1003"})], 1, 1),
        llm.Reply("19 December.", [], 1, 1),
    )
    agent.run("Where is pw-1003?")
    finished = {s.name: s for s in spans.get_finished_spans()}
    assert finished["execute_tool order_details"].attributes["bookdesk.order_id"] == "PW-1003"
    assert finished["invoke_agent BookDesk"].attributes["bookdesk.order_id"] == "PW-1003"


def test_no_order_number_no_attribute(scripted, spans):
    scripted(llm.Reply("Hello!", [], 1, 1))
    agent.run("Hi")
    assert all("bookdesk.order_id" not in s.attributes for s in spans.get_finished_spans())
