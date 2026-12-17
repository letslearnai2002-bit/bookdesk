"""Tracing with OpenTelemetry: a span for each question, model call and tool call.

Off by default. BOOKDESK_TRACE=console prints spans in the terminal.
"""

import atexit
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

tracer = trace.get_tracer("bookdesk")


def setup() -> None:
    mode = os.environ.get("BOOKDESK_TRACE", "")
    if not mode or isinstance(trace.get_tracer_provider(), TracerProvider):
        return
    provider = TracerProvider(resource=Resource.create({"service.name": "bookdesk"}))
    if mode == "console":
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    atexit.register(provider.shutdown)
