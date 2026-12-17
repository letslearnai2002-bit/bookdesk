"""python -m bookdesk seed | ask "question" | chat"""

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
    args = parser.parse_args()
    tracing.setup()

    if args.command == "seed":
        shop.seed()
        print(f"shop reset: {len(shop.ORDERS)} orders in {shop.db_path()}")
    elif args.command == "ask":
        print(f"({llm.provider()}, {llm.model_for('agent')})")
        show(agent.run(args.question))
    else:
        history: list[dict] = []
        while question := input("You: ").strip():
            result = agent.run(question, history)
            show(result)
            history = result.messages[1:]


if __name__ == "__main__":
    main()
