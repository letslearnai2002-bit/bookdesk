"""Read BookDesk's conversations back from traces: a file (BOOKDESK_TRACE=file) or Langfuse."""

import base64
import json
import os
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

AGENT_SPAN = "invoke_agent BookDesk"
TOOL_PREFIX = "execute_tool "
CHAT_PREFIX = "chat "


def conversation(trace_id, question, answer, tools, **measures) -> dict:
    return {"trace_id": trace_id, "question": question, "answer": answer, "tools": tools,
            "started": measures.get("started"), "seconds": measures.get("seconds"),
            "input_tokens": measures.get("input_tokens", 0),
            "output_tokens": measures.get("output_tokens", 0),
            "model": measures.get("model", ""), "cost": measures.get("cost")}  # fmt: skip


def from_file(path: str, since: datetime | None = None) -> list[dict]:
    """Rebuild each question from the spans BOOKDESK_TRACE=file wrote."""
    spans = defaultdict(list)
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            span = json.loads(line)
            spans[span["trace_id"]].append(span)
    conversations = []
    for trace_id, group in spans.items():
        group.sort(key=lambda s: s["start"])
        for root in (s for s in group if s["name"] == AGENT_SPAN):
            started = datetime.fromtimestamp(root["start"] / 1e9, UTC)
            if since and started < since:
                continue
            attrs = root["attributes"]
            chats = [s for s in group if s["name"].startswith(CHAT_PREFIX)]
            tools = [
                {"name": s["attributes"].get("gen_ai.tool.name", ""),
                 "result": s["attributes"].get("output.value", "")}
                for s in group if s["name"].startswith(TOOL_PREFIX)
            ]  # fmt: skip
            conversations.append(
                conversation(
                    trace_id,
                    attrs.get("input.value", ""),
                    attrs.get("output.value", ""),
                    tools,
                    started=started.isoformat(),
                    seconds=(root["end"] - root["start"]) / 1e9 if root.get("end") else None,
                    input_tokens=attrs.get("gen_ai.usage.input_tokens", 0),
                    output_tokens=attrs.get("gen_ai.usage.output_tokens", 0),
                    model=chats[0]["attributes"].get("gen_ai.request.model", "") if chats else "",
                )  # fmt: skip
            )
    return conversations


def from_langfuse(limit: int, since: datetime | None = None) -> list[dict]:
    """The same conversations, read back through the Langfuse observations API (last 7 days)."""
    since = since or datetime.now(UTC) - timedelta(days=7)
    conversations = []
    for trace_id, rows in langfuse_traces(since).items():
        rows.sort(key=lambda o: o["startTime"])
        root = next((o for o in rows if o["name"] == AGENT_SPAN), None)
        if root is None:
            continue
        chats = [o for o in rows if o["name"].startswith(CHAT_PREFIX)]
        usage = [o.get("usageDetails") or {} for o in chats]
        tools = [
            {"name": o["name"].removeprefix(TOOL_PREFIX), "result": text(o.get("output"))}
            for o in rows if o.get("type") == "TOOL" or o["name"].startswith(TOOL_PREFIX)
        ]  # fmt: skip
        costs = [o["totalCost"] for o in rows if o.get("totalCost") is not None]
        started = datetime.fromisoformat(root["startTime"])
        ended = datetime.fromisoformat(root["endTime"]) if root.get("endTime") else None
        conversations.append(
            conversation(
                trace_id,
                text(root.get("input")),
                text(root.get("output")),
                tools,
                started=started.isoformat(),
                seconds=(ended - started).total_seconds() if ended else None,
                input_tokens=sum(u.get("input", 0) or 0 for u in usage),
                output_tokens=sum(u.get("output", 0) or 0 for u in usage),
                model=(chats[0].get("model") or "") if chats else "",
                cost=sum(costs) if costs else None,
            )  # fmt: skip
        )
        if len(conversations) == limit:
            break
    return conversations


def langfuse_traces(since: datetime) -> dict[str, list[dict]]:
    """Observations that started after SINCE, grouped by trace, newest trace first.

    Langfuse returns observation rows (spans), newest first, a page at a time; a trace is the
    rows that share a traceId. Tool spans come back as type TOOL, named after the tool.
    """
    public, secret = os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"]
    base = os.environ.get("LANGFUSE_BASE_URL") or os.environ.get("LANGFUSE_HOST")
    host = (base or "https://cloud.langfuse.com").rstrip("/")
    token = base64.b64encode(f"{public}:{secret}".encode()).decode()
    until = datetime.now(UTC) + timedelta(minutes=1)
    params = {
        "fields": "core,basic,io,usage,model",
        "fromStartTime": since.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "toStartTime": until.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "limit": 1000,
    }
    traces = defaultdict(list)
    while True:
        url = f"{host}/api/public/v2/observations?{urllib.parse.urlencode(params)}"
        request = urllib.request.Request(url, headers={"Authorization": f"Basic {token}"})
        with urllib.request.urlopen(request, timeout=30) as response:
            page = json.load(response)
        for row in page["data"]:
            traces[row["traceId"]].append(row)
        cursor = (page.get("meta") or {}).get("cursor")
        if not cursor:
            return traces
        params["cursor"] = cursor


def text(value) -> str:
    return value if isinstance(value, str) else json.dumps(value) if value is not None else ""
