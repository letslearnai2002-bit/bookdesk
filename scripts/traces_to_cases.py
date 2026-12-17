"""Turn real conversations from traces into draft test cases.

    python scripts/traces_to_cases.py traces.jsonl            # from BOOKDESK_TRACE=file
    python scripts/traces_to_cases.py langfuse --limit 50     # from Langfuse Cloud

Only conversations worth a second look become drafts: a tool returned an error, the answer
mentions WORD (--contains), or every one when --all is given. A draft records what happened;
you still decide what *should* happen and fill in "expect" before moving it into the dataset.
"""

import argparse
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

AGENT_SPAN = "invoke_agent BookDesk"
TOOL_PREFIX = "execute_tool "


def from_file(path: str) -> list[dict]:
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
            tools = [s for s in group if s["name"].startswith(TOOL_PREFIX)]
            conversations.append(
                {
                    "trace_id": trace_id,
                    "question": root["attributes"].get("input.value", ""),
                    "answer": root["attributes"].get("output.value", ""),
                    "tools": [
                        {
                            "name": s["attributes"].get("gen_ai.tool.name", ""),
                            "result": s["attributes"].get("output.value", ""),
                        }
                        for s in tools
                    ],
                }
            )
    return conversations


def from_langfuse(limit: int, days: int = 7) -> list[dict]:
    """The same conversations, read back through the Langfuse observations API."""
    since = datetime.now(UTC) - timedelta(days=days)
    conversations = []
    for trace_id, rows in langfuse_traces(since).items():
        rows.sort(key=lambda o: o["startTime"])
        root = next((o for o in rows if o["name"] == AGENT_SPAN), None)
        if root is None:
            continue
        conversations.append(
            {
                "trace_id": trace_id,
                "question": text(root.get("input")),
                "answer": text(root.get("output")),
                "tools": [
                    {"name": o["name"].removeprefix(TOOL_PREFIX), "result": text(o.get("output"))}
                    for o in rows
                    if o.get("type") == "TOOL" or o["name"].startswith(TOOL_PREFIX)
                ],
            }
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
        "fields": "core,basic,io",
        "fromStartTime": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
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


def worth_a_look(conversation: dict, contains: list[str]) -> str:
    """The reason to keep this conversation, or "" to skip it."""
    for tool in conversation["tools"]:
        if '"error"' in tool["result"]:
            return f"{tool['name']} returned an error"
    answer = conversation["answer"].lower()
    for word in contains:
        if word.lower() in answer:
            return f"answer mentions {word!r}"
    return ""


def draft(conversation: dict, reason: str) -> dict:
    return {
        "id": f"trace-{conversation['trace_id'][:8]}",
        "input": conversation["question"],
        "difficulty": "",
        "tags": ["from-traces"],
        "expect": {},
        "draft": {
            "why": reason,
            "answer_was": conversation["answer"],
            "tools_were": [t["name"] for t in conversation["tools"]],
            "todo": "Fill in expect with what SHOULD happen, delete this draft block, then "
            "add the case to datasets/build_cases.py.",
        },
    }


def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", help="a traces.jsonl file, or 'langfuse'")
    parser.add_argument("--limit", type=int, default=50, help="Langfuse traces to read")
    parser.add_argument("--contains", action="append", default=[], help="keep answers with WORD")
    parser.add_argument("--all", action="store_true", help="keep every conversation")
    parser.add_argument("--out", default="datasets/drafts.jsonl")
    args = parser.parse_args(argv)

    conversations = (
        from_langfuse(args.limit) if args.source == "langfuse" else from_file(args.source)
    )
    drafts = []
    for c in conversations:
        reason = "kept with --all" if args.all else worth_a_look(c, args.contains)
        if reason and c["question"]:
            drafts.append(draft(c, reason))
    with open(args.out, "a", encoding="utf-8") as f:
        f.writelines(json.dumps(d) + "\n" for d in drafts)
    print(f"Read {len(conversations)} conversations, wrote {len(drafts)} drafts to {args.out}")
    for d in drafts:
        print(f"  {d['id']}: {d['draft']['why']}: {d['input'][:60]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
