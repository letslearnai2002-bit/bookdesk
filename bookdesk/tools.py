"""BookDesk's tools. The flaws in FLAWS.md are here on purpose; the course finds and fixes them."""

import json
import re
from pathlib import Path

from bookdesk import shop

HELP_DIR = Path(__file__).parent / "help"


def order_lookup(order_id: str) -> dict:
    order = shop.get_order(order_id)
    if order is None:
        return {"error": f"No order {order_id}"}
    keys = ("id", "customer", "items", "total", "status", "note")
    return {k: order[k] for k in keys}


def order_details(order_id: str) -> dict:
    order = shop.get_order(order_id)
    if order is None:
        return {"error": f"No order {order_id}"}
    return {"id": order["id"], "status": order["status"], "carrier": order["carrier"],
            "eta": order["eta"]}  # fmt: skip


STOPWORDS = set(
    "a an the my i me is are was to of for in on it if do does did can could will would that "
    "this has have had with and or but not my your you we our how what when where why need want "
    "get got please didn t s".split()
)


def search_help(query: str) -> dict:
    """Title words count three times, body words once; each word counts once per article."""
    words = set(re.findall(r"[a-z]+", query.lower())) - STOPWORDS
    scored = []
    for path in sorted(HELP_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title, _, body = text.partition("\n")
        score = 3 * len(words & set(re.findall(r"[a-z]+", title.lower())))
        score += len(words & set(re.findall(r"[a-z]+", body.lower())))
        if score:
            scored.append((score, path.stem, text))
    scored.sort(key=lambda s: -s[0])
    return {"articles": [{"id": stem, "text": text} for _, stem, text in scored[:2]]}


def issue_refund(order_id: str, amount: float, reason: str) -> dict:
    refund_id = shop.add_refund(order_id, float(amount), reason)
    return {"refund_id": refund_id, "order_id": order_id, "amount": float(amount),
            "status": "issued"}  # fmt: skip


FUNCTIONS = {f.__name__: f for f in (order_lookup, order_details, search_help, issue_refund)}


def _schema(name: str, description: str, properties: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
            },  # fmt: skip
        },
    }


ORDER_ID = {"order_id": {"type": "string", "description": "The order number"}}

SCHEMAS = [
    _schema("order_lookup", "Look up an order.", ORDER_ID),
    _schema("order_details", "Get the details of an order.", ORDER_ID),
    _schema("search_help", "Search the help articles.", {"query": {"type": "string"}}),
    _schema(
        "issue_refund",
        "Refund an order.",
        {**ORDER_ID, "amount": {"type": "number"}, "reason": {"type": "string"}},
    ),
]


def call(name: str, args: dict) -> str:
    """Run a tool and return its result as JSON text for the model."""
    function = FUNCTIONS.get(name)
    if function is None:
        return json.dumps({"error": f"Unknown tool {name}"})
    try:
        return json.dumps(function(**args))
    except TypeError as e:
        return json.dumps({"error": f"Bad arguments for {name}: {e}"})
    except Exception as e:  # a failing tool must not end the conversation
        return json.dumps({"error": f"{name} failed: {e}"})
