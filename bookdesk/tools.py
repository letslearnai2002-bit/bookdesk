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
    eta = order["eta"]
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", eta):
        note = "Exact date from the carrier." if order["status"] == "shipped" else "Delivered on."
    elif eta:
        note = f"No exact date: the carrier only says '{eta}'. Do not name a day."
        eta = None
    else:
        note = "No date yet: the carrier has not scanned the parcel. Do not guess a date."
        eta = None
    return {"id": order["id"], "status": order["status"], "carrier": order["carrier"],
            "eta": eta, "eta_note": note}  # fmt: skip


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


APPROVAL_LIMIT = 50


def issue_refund(order_id: str, amount: float, reason: str) -> dict:
    order = shop.get_order(order_id)
    if order is None:
        return {"error": f"No order {order_id}; nothing refunded"}
    if order["status"] == "cancelled":
        return {"error": f"{order['id']} was cancelled and already refunded"}
    already = sum(r["amount"] for r in shop.refunds() if r["order_id"] == order["id"])
    left = round(order["total"] - already, 2)
    if not 0 < amount <= left:
        return {"error": f"Amount must be more than 0 and at most {left:.2f} for {order['id']}"}
    if amount > APPROVAL_LIMIT:
        approval_id = shop.add_approval(order["id"], float(amount), reason)
        message = (
            f"Refunds over ${APPROVAL_LIMIT} need a team member's approval. "
            "Tell the customer we will email them; do not say it is refunded."
        )
        return {"approval_id": approval_id, "order_id": order["id"], "amount": float(amount),
                "status": "waiting_for_approval", "message": message}  # fmt: skip
    refund_id = shop.add_refund(order["id"], float(amount), reason)
    return {"refund_id": refund_id, "order_id": order["id"], "amount": float(amount),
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
    _schema(
        "order_lookup",
        "What was ordered: customer name, items, total paid, order status and the customer's "
        "note. Use for questions about what is in an order or what it cost, and before any refund.",
        ORDER_ID,
    ),
    _schema(
        "order_details",
        "Delivery tracking: status, carrier and estimated delivery date (eta; may be empty if the "
        "carrier has not scanned the parcel). Use for 'where is my order' and delivery questions.",
        ORDER_ID,
    ),
    _schema(
        "search_help",
        "Search Pagewise's help articles (returns, refunds, delivery times, lost or damaged "
        "parcels, cancelling, ebooks, gift cards). Use for any question about policy.",
        {"query": {"type": "string", "description": "a few keywords, e.g. 'return ebook'"}},
    ),
    _schema(
        "issue_refund",
        "Refund money to the customer's card. Only when the help articles allow it. Refunds "
        "over $50 wait for a team member's approval.",
        {**ORDER_ID, "amount": {"type": "number"}, "reason": {"type": "string"}},
    ),
]


TYPES = {"string": str, "number": (int, float)}


def check_args(name: str, args: dict) -> str:
    """Hold each tool call to its schema before it runs: right names, right types."""
    schema = next(t["function"]["parameters"] for t in SCHEMAS if t["function"]["name"] == name)
    for key in schema["required"]:
        if key not in args:
            return f"missing {key}"
    for key, value in args.items():
        spec = schema["properties"].get(key)
        if spec is None:
            return f"unexpected {key}"
        wanted = spec.get("type")
        if wanted and (isinstance(value, bool) or not isinstance(value, TYPES[wanted])):
            return f"{key} must be a {wanted}"
    return ""


def call(name: str, args: dict) -> str:
    """Run a tool and return its result as JSON text for the model."""
    function = FUNCTIONS.get(name)
    if function is None:
        return json.dumps({"error": f"Unknown tool {name}"})
    if problem := check_args(name, args):
        return json.dumps({"error": f"Bad arguments for {name}: {problem}"})
    try:
        return json.dumps(function(**args))
    except TypeError as e:
        return json.dumps({"error": f"Bad arguments for {name}: {e}"})
    except Exception as e:  # a failing tool must not end the conversation
        return json.dumps({"error": f"{name} failed: {e}"})
