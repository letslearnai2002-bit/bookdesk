"""One small model client for Gemini, OpenAI and Ollama (all three speak the OpenAI API)."""

import json
import os
from dataclasses import dataclass, field

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# provider: (base_url, key variable, agent model, judge model)
PROVIDERS = {
    "gemini": (
        "https://generativelanguage.googleapis.com/v1beta/openai/",
        "GEMINI_API_KEY",
        "gemini-3.9-flash",
        "gemini-4-hydrogen",
    ),
    "openai": (None, "OPENAI_API_KEY", "gpt-5-mini", "gpt-5"),
    "ollama": ("http://localhost:11434/v1", None, "llama3.2", "llama3.2"),
}


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict
    # Gemini puts a thought signature here; it must be sent back with the call.
    extra: dict = field(default_factory=dict)


@dataclass
class Reply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


def provider() -> str:
    return os.environ.get("BOOKDESK_PROVIDER", "gemini")


def model_for(role: str) -> str:
    """role is 'agent' or 'judge'; AGENT_MODEL / JUDGE_MODEL in .env override the defaults."""
    _, _, agent, judge = PROVIDERS[provider()]
    return os.environ.get(f"{role.upper()}_MODEL") or (agent if role == "agent" else judge)


def client() -> OpenAI:
    base_url, key_var, _, _ = PROVIDERS[provider()]
    key = os.environ.get(key_var) if key_var else "ollama"
    if not key:
        raise SystemExit(f"Set {key_var} in .env (see SETUP.md)")
    return OpenAI(base_url=base_url, api_key=key, max_retries=6, timeout=120)


def chat(messages: list[dict], tools: list[dict] | None = None, role: str = "agent") -> Reply:
    kwargs = {"tools": tools} if tools else {}
    response = client().chat.completions.create(model=model_for(role), messages=messages, **kwargs)
    message = response.choices[0].message
    calls = [
        ToolCall(
            c.id, c.function.name, json.loads(c.function.arguments or "{}"), c.model_extra or {}
        )
        for c in message.tool_calls or []
    ]
    usage = response.usage
    return Reply(
        text=message.content or "",
        tool_calls=calls,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
    )
