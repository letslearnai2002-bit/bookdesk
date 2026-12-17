# Setup guide

Everything the course installs, step by step, for Mac and Windows. Do steps 1-5 before section 1.
Langfuse (step 6) is needed from lecture 4.3, Node.js (step 3) from lecture 5.4, GitHub from 6.1.
Ollama (step 8) is optional.

Windows commands are for PowerShell. If a command is the same on both, it is shown once.

## 1. Python 3.11 or newer (the course uses 3.12)

- Mac: install from https://www.python.org/downloads/ or run `brew install python@3.12`.
- Windows: `winget install Python.Python.3.12`, then close and reopen PowerShell.

Check: `python3 --version` (Mac) or `python --version` (Windows) shows 3.11 or newer.

## 2. git

- Mac: `xcode-select --install` (or `brew install git`).
- Windows: `winget install Git.Git`, then reopen PowerShell.

Check: `git --version`.

## 3. Node.js 20 or newer (for the red team in lecture 5.4)

- Mac: install the LTS version from https://nodejs.org or run `brew install node`.
- Windows: `winget install OpenJS.NodeJS.LTS`, then reopen PowerShell.

Check: `node --version` and `npx --version`. promptfoo itself downloads the first time you run
`npx promptfoo@0.128.0`; nothing else to install.

## 4. The project

```bash
git clone https://github.com/letslearnai2002-bit/bookdesk
cd bookdesk
```

Mac:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Windows:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

If PowerShell refuses to run the activate script, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

Check (no model calls, no cost): `python -m pytest -q` ends with "passed".

Every time you open a new terminal for the course: `cd bookdesk`, then activate (`source
.venv/bin/activate` or `.venv\Scripts\activate`).

Lecture 6.5 needs one extra package: `pip install -e ".[roombot]"`.

## 5. A Gemini API key, and a cap on what you can spend

1. Go to https://aistudio.google.com/apikey, sign in with a Google account, click **Create API
   key**, and copy it.
2. Copy the example settings file and put the key in it:
   - Mac: `cp .env.example .env`
   - Windows: `copy .env.example .env`

   Open `.env` in your editor and paste the key after `GEMINI_API_KEY=`. `.env` is in
   `.gitignore`; never commit it, paste it into a chat, or show it on screen.
3. Check: `python -m bookdesk seed`, then `python -m bookdesk ask "Where is my order PW-1003?"`.
   You should see a tool call and an answer that mentions the 19th.

**Free or paid tier.** A new key is on the free tier: no cost, but a limit on requests per minute
and per day (see your limits in AI Studio under **Rate limits**), and Google may use your prompts
to improve its products. The free tier is fine for every lecture except the larger runs marked
"paid tier recommended" on the follow-along cards. On the free tier, add `--workers 2` to
`python -m evalkit run` and use `datasets/quick.jsonl` (20 cases) instead of the full 60. When
Google says "too many requests", evalkit waits and retries on its own.

**Paid tier.** In AI Studio, open **Billing** and set up billing for the project. Then cap your
spend two ways:
- In the Google Cloud console, **Billing > Budgets & alerts**: create a budget (for example $10)
  with email alerts at 50%, 90% and 100%. A budget warns you; it does not stop spending.
- In the course: `python -m evalkit run ... --max-cost 0.50` stops starting new cases once a run
  has cost 50 cents. Every run prints its cost.

## 6. Langfuse Cloud (from lecture 4.3)

1. Sign up at https://cloud.langfuse.com (free tier, no card). Pick a region: EU
   (cloud.langfuse.com) or US (us.cloud.langfuse.com).
2. Create an organisation and a project (any names).
3. In the project, open **Settings > API Keys > Create new API keys**.
4. Add three lines to `.env`, using the values Langfuse shows:

```
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

Use `https://us.cloud.langfuse.com` if you picked the US region.

## 7. GitHub (lectures 6.1 and 6.3)

You need a GitHub account and your own copy of the project on GitHub:
create an empty repository named `bookdesk` on github.com (no README), then

```bash
git remote rename origin course
git remote add origin https://github.com/YOUR-NAME/bookdesk.git
git push -u origin main
```

In the repository, open **Settings > Secrets and variables > Actions** and add `GEMINI_API_KEY`
(lecture 6.1), then `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`
(lecture 6.3).

## 8. Ollama, to practise for free (optional)

Ollama runs a model on your own computer: no key, no cost, no data leaves your machine.

- Mac: `brew install ollama` (or the app from https://ollama.com), then `ollama serve` in its own
  terminal if the app is not running.
- Windows: `winget install Ollama.Ollama`; it runs in the background.

Then `ollama pull llama3.2` (a 2 GB download; about 8 GB of memory is enough) and set
`BOOKDESK_PROVIDER=ollama` in `.env`.

Expect lower and different scores than the videos: the finished BookDesk passes about 13 of the 20
quick-set cases with llama3.2, against 19 with Gemini. Ollama also becomes the judge, and a small
local model is a poor judge, so use Gemini for lectures 2.3, 2.4, 3.3, 5.4 and 6.3.

## OpenAI

`BOOKDESK_PROVIDER=openai` with `OPENAI_API_KEY` in `.env` uses `gpt-5-mini` as the agent and
`gpt-5` as the judge. The course was not recorded with OpenAI, so scores will differ, and costs
show as unknown until you add the prices to `evalkit/prices.py`.

## Changing the model for one lecture

Some lectures use a smaller model, `gemini-3.5-flash-lite`, because the default model hides a
flaw the lecture needs to show. The follow-along card says when. For that lecture:

- Mac: `export AGENT_MODEL=gemini-3.5-flash-lite`, and `unset AGENT_MODEL` afterwards.
- Windows: `$env:AGENT_MODEL="gemini-3.5-flash-lite"`, and `Remove-Item Env:AGENT_MODEL`
  afterwards.

A value set in the terminal wins over `.env`, and lasts until you close the terminal.

**Windows and the red team (5.4):** in `promptfooconfig.yaml`, change `pythonExecutable:
.venv/bin/python` to `pythonExecutable: .venv\Scripts\python.exe`.

## When something goes wrong

| What you see | Fix |
|---|---|
| `Set GEMINI_API_KEY in .env` | `.env` is missing or the key line is empty; you must run commands from the `bookdesk` folder |
| `ModuleNotFoundError: bookdesk` | the virtual environment is not active: run the activate command again |
| 429 "too many requests" or "resource exhausted" | free-tier limit: wait a minute, use `--workers 2` and the quick set |
| 400 "API key not valid" | copy the key again from AI Studio; no spaces or quotes around it in `.env` |
| No traces in Langfuse | `BOOKDESK_TRACE=langfuse` is not set, or `LANGFUSE_BASE_URL` points at the other region |
| `npx: command not found` | Node.js is not installed or the terminal was opened before installing it |
| Ollama: "connection refused" | start Ollama (`ollama serve`) and check `ollama list` shows llama3.2 |
