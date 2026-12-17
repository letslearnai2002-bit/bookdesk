"""Tracing with OpenTelemetry: a span for each question, model call and tool call.

Off by default. BOOKDESK_TRACE=console prints spans in the terminal; BOOKDESK_TRACE=file appends
them to traces.jsonl (or BOOKDESK_TRACE_FILE); BOOKDESK_TRACE=langfuse sends them to Langfuse
(LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL in .env).
"""

import atexit
import base64
import json
import os
import threading

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

tracer = trace.get_tracer("bookdesk")


def setup() -> None:
    mode = os.environ.get("BOOKDESK_TRACE", "")
    if not mode or isinstance(trace.get_tracer_provider(), TracerProvider):
        return
    provider = TracerProvider(resource=Resource.create({"service.name": "bookdesk"}))
    if mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif mode == "file":
        path = os.environ.get("BOOKDESK_TRACE_FILE", "traces.jsonl")
        provider.add_span_processor(SimpleSpanProcessor(FileExporter(path)))
    elif mode == "langfuse":
        provider.add_span_processor(BatchSpanProcessor(langfuse_exporter()))
    trace.set_tracer_provider(provider)
    atexit.register(provider.shutdown)


class FileExporter(SpanExporter):
    """One JSON object per span, enough to rebuild a trace without any service."""

    def __init__(self, path: str):
        self.path = path
        self.lock = threading.Lock()

    def export(self, spans) -> SpanExportResult:
        lines = [json.dumps(span_record(s)) + "\n" for s in spans]
        with self.lock, open(self.path, "a", encoding="utf-8") as f:
            f.writelines(lines)
        return SpanExportResult.SUCCESS


def span_record(span) -> dict:
    return {
        "trace_id": format(span.context.trace_id, "032x"),
        "span_id": format(span.context.span_id, "016x"),
        "parent_id": format(span.parent.span_id, "016x") if span.parent else None,
        "name": span.name,
        "start": span.start_time,
        "end": span.end_time,
        "attributes": dict(span.attributes or {}),
    }


def langfuse_settings() -> tuple[str, dict]:
    """Langfuse accepts OpenTelemetry directly; the keys go in a Basic auth header."""
    public, secret = os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"]
    base = os.environ.get("LANGFUSE_BASE_URL") or os.environ.get("LANGFUSE_HOST")
    host = (base or "https://cloud.langfuse.com").rstrip("/")
    token = base64.b64encode(f"{public}:{secret}".encode()).decode()
    return f"{host}/api/public/otel/v1/traces", {"Authorization": f"Basic {token}"}


def langfuse_exporter():
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    endpoint, headers = langfuse_settings()
    return OTLPSpanExporter(endpoint=endpoint, headers=headers)
