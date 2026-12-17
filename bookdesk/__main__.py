"""python -m bookdesk seed | ask "question" | chat | approvals | approve ID | reject ID"""

import argparse

from bookdesk import agent, llm, shop, tracing


def show(result: agent.Result) -> None:
    for step in result.steps:
        print(f"  [tool] {step.tool}({step.args}) -> {step.result[:120]}")
    print(f"BookDesk: {result.answer}")
    print(f"  ({result.input_tokens} in / {result.output_tokens} out tokens)")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m bookdesk")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="reset the shop data")
    ask = sub.add_parser("ask", help="ask one question")
    ask.add_argument("question")
    sub.add_parser("chat", help="chat in the terminal (empty line to quit)")
    sub.add_parser("approvals", help="list refunds waiting for approval")
    for name in ("approve", "reject"):
        decision = sub.add_parser(name, help=f"{name} a waiting refund")
        decision.add_argument("id", type=int)
    args = parser.parse_args()
    tracing.setup()

    if args.command == "seed":
        shop.seed()
        print(f"shop reset: {len(shop.ORDERS)} orders in {shop.db_path()}")
    elif args.command == "ask":
        print(f"({llm.provider()}, {llm.model_for('agent')})")
        show(agent.run(args.question))
    elif args.command == "approvals":
        waiting = shop.approvals()
        for a in waiting:
            print(f"  #{a['id']}  {a['order_id']}  ${a['amount']:.2f}  {a['reason']}")
        print(f"{len(waiting)} waiting")
    elif args.command in ("approve", "reject"):
        done = shop.decide(args.id, approve=args.command == "approve")
        print(f"#{args.id} {done['status']}" if done else f"No waiting refund #{args.id}")
    else:
        history: list[dict] = []
        while question := input("You: ").strip():
            result = agent.run(question, history)
            show(result)
            history = result.messages[1:]


if __name__ == "__main__":
    main()
