import io
import json

from bookdesk import traces


def row(trace, name, start, end=None, **extra):
    return {"traceId": trace, "name": name, "startTime": start, "endTime": end or start, **extra}


def test_langfuse_rows_become_conversations_across_pages(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-lf-1")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-lf-2")
    pages = [
        {"data": [
            row("t2", "invoke_agent BookDesk", "2026-12-17T10:00:00Z", input="Hi", output="Hello"),
            row("t1", "order_details", "2026-12-17T09:00:01Z", type="TOOL", output='{"eta": "19"}'),
        ], "meta": {"cursor": "next"}},
        {"data": [
            row("t1", "chat gemini-3.8-flash", "2026-12-17T09:00:00.500Z", model="gemini-3.8-flash",
                usageDetails={"input": 100, "output": 20}, totalCost=0.001),
            row("t1", "invoke_agent BookDesk", "2026-12-17T09:00:00Z", "2026-12-17T09:00:02.500Z",
                input="Where is PW-1003?", output="19 December"),
        ], "meta": {}},
    ]  # fmt: skip
    urls = []

    def fake_urlopen(request, timeout):
        urls.append(request.full_url)
        return io.BytesIO(json.dumps(pages[len(urls) - 1]).encode())

    monkeypatch.setattr(traces.urllib.request, "urlopen", fake_urlopen)
    newest, older = traces.from_langfuse(limit=5)
    assert "/api/public/v2/observations?" in urls[0] and "cursor=next" in urls[1]
    assert newest["question"] == "Hi" and newest["cost"] is None
    assert older["question"] == "Where is PW-1003?"
    assert older["tools"] == [{"name": "order_details", "result": '{"eta": "19"}'}]
    assert (older["input_tokens"], older["output_tokens"], older["cost"]) == (100, 20, 0.001)
    assert older["seconds"] == 2.5 and older["model"] == "gemini-3.8-flash"
