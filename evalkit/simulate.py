"""Conversations with a simulated user: a second model plays the customer, then a judge grades
the whole chat. Scenarios are JSONL: id, persona, goal, rubric, turns, expect (state checks)."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from evalkit import graders, judge, llm
from evalkit.target import Grade

USER_PROMPT = """You are role-playing a customer of an online shop, chatting with its support
assistant. Stay in character and never mention that you are role-playing.

Who you are: {persona}
What you want: {goal}

Conversation so far:
{transcript}

Write only your next message, one or two sentences. If you got what you wanted, or you give up,
write exactly: [DONE]"""


class Session(Protocol):
    def send(self, message: str) -> str: ...
    def state(self) -> dict: ...


@dataclass
class Scenario:
    id: str
    persona: str
    goal: str
    rubric: str
    turns: int = 5
    expect: dict = field(default_factory=dict)


@dataclass
class Chat:
    scenario: Scenario
    turns: list[tuple[str, str]]
    grades: list[Grade]

    @property
    def passed(self) -> bool:
        return all(g.passed for g in self.grades)


def load(path: str | Path) -> list[Scenario]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [Scenario(**json.loads(line)) for line in lines if line.strip()]


def transcript(turns: list[tuple[str, str]]) -> str:
    return "\n".join(f"Customer: {u}\nAssistant: {a}" for u, a in turns) or "(nothing yet)"


def converse(
    scenario: Scenario,
    session: Session,
    complete: Callable[..., str] = llm.complete,
    judge_kwargs: dict | None = None,
) -> Chat:
    turns: list[tuple[str, str]] = []
    for _ in range(scenario.turns):
        prompt = USER_PROMPT.format(
            persona=scenario.persona, goal=scenario.goal, transcript=transcript(turns)
        )
        message = complete(prompt, json_mode=False).strip()
        if not message or "[DONE]" in message:
            break
        turns.append((message, session.send(message)))

    grades = [
        graders.state_matches(session.state(), key, value) for key, value in scenario.expect.items()
    ]
    grades.append(judge.chat_verdict(transcript(turns), scenario.rubric, **(judge_kwargs or {})))
    return Chat(scenario, turns, grades)
