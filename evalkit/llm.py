"""The judge's model client. Separate from the agent's, so evalkit works with any agent."""

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# provider: (base_url, key variable, default judge model)
PROVIDERS = {
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "GEMINI_API_KEY",
        "gemini-4-hydrogen",
    ),
    "openai": (None, "OPENAI_API_KEY", "gpt-5"),
    "ollama": ("http://localhost:11434/v1", None, "llama3.2"),
}


def provider() -> str:
    return os.environ.get("EVALKIT_PROVIDER") or os.environ.get("BOOKDESK_PROVIDER", "gemini")


def judge_model() -> str:
    return os.environ.get("JUDGE_MODEL") or PROVIDERS[provider()][2]


def complete(prompt: str, json_mode: bool = True) -> str:
    """One prompt in, text out (JSON unless json_mode is False)."""
    base_url, key_var, _ = PROVIDERS[provider()]
    key = os.environ.get(key_var) if key_var else "ollama"
    if not key:
        raise SystemExit(f"Set {key_var} in .env")
    client = OpenAI(base_url=base_url, api_key=key, max_retries=6, timeout=120)
    response = client.chat.completions.create(
        model=judge_model(),
        messages=[{"role": "user", "content": prompt}],
        **({"response_format": {"type": "json_object"}} if json_mode else {}),
    )
    return response.choices[0].message.content or ""
