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
