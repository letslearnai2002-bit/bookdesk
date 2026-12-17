"""Tracing with OpenTelemetry: a span for each question, model call and tool call.

Off by default. BOOKDESK_TRACE=console prints spans in the terminal; BOOKDESK_TRACE=langfuse
sends them to Langfuse (LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY and LANGFUSE_BASE_URL in .env).
"""

import atexit
import base64
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
)

tracer = trace.get_tracer("bookdesk")


def setup() -> None:
    mode = os.environ.get("BOOKDESK_TRACE", "")
    if not mode or isinstance(trace.get_tracer_provider(), TracerProvider):
        return
    provider = TracerProvider(resource=Resource.create({"service.name": "bookdesk"}))
    if mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    elif mode == "langfuse":
        provider.add_span_processor(BatchSpanProcessor(langfuse_exporter()))
    trace.set_tracer_provider(provider)
    atexit.register(provider.shutdown)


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
