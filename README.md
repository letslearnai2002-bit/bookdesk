# BookDesk

A customer-support agent for Pagewise, a made-up online bookshop. Plain Python, no framework:
a model, four tools and a loop. It has four flaws built in (see `FLAWS.md`); the course measures
them, traces them and fixes them.

## Run it

Full setup for Mac and Windows, keys and spending caps: `SETUP.md`.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env        # then add your key
python -m bookdesk seed     # reset the shop data
python -m bookdesk ask "Where is my order PW-1003?"
python -m bookdesk chat
python -m pytest -q         # unit tests; no model calls, no cost
```

## Layout

| Path | What it is |
|---|---|
| `bookdesk/llm.py` | the model client: Gemini, OpenAI or Ollama through one API |
| `bookdesk/agent.py` | the agent loop |
| `bookdesk/tools.py` | the tools: `order_lookup`, `order_details`, `search_help`, `issue_refund` |
| `bookdesk/shop.py` | orders and refunds in SQLite |
| `bookdesk/help/` | help articles, found by keyword search |
| `bookdesk/guardrails.py` | input, tool-result and answer checks (section 5) |
| `bookdesk/tracing.py`, `bookdesk/traces.py` | OpenTelemetry spans to the terminal, a file or Langfuse, and reading them back (section 4) |
| `evalkit/` | the eval library the course builds: cases, graders, judge, runner, report, compare |
| `evals/` | connects agents to evalkit: `bookdesk_target.py`, `roombot_target.py`, `promptfoo_target.py` |
| `datasets/` | test cases (`bookdesk.jsonl`, `quick.jsonl`), conversations, guardrail labels |
| `scripts/` | traces to draft cases, guardrail mistakes per threshold, the daily live check |
| `roombot/` | a second agent, built with PydanticAI (`pip install -e ".[roombot]"`), for lecture 6.5 |
| `promptfooconfig.yaml` | the red-team setup (lecture 5.4) |
| `.github/workflows/` | evals on every pull request, and the daily live check |

## Run the evals

```bash
python -m evalkit run datasets/quick.jsonl                      # 20 cases
python -m evalkit run datasets/bookdesk.jsonl --repeats 3 --judge
python -m evalkit run datasets/quick.jsonl --retry-failed --max-cost 0.50 --min-pass 0.7
python -m evalkit compare runs/OLD.json runs/NEW.json
python -m evalkit run datasets/roombot.jsonl --target evals.roombot_target:run
```

