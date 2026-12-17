"""Turn real conversations from traces into draft test cases.

    python scripts/traces_to_cases.py traces.jsonl            # from BOOKDESK_TRACE=file
    python scripts/traces_to_cases.py langfuse --limit 50     # from Langfuse Cloud

Only conversations worth a second look become drafts: a tool returned an error, the answer
mentions WORD (--contains), or every one when --all is given. A draft records what happened;
you still decide what *should* happen and fill in "expect" before moving it into the dataset.
"""

import argparse
import json
import sys

from dotenv import load_dotenv

from bookdesk.traces import from_file, from_langfuse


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
