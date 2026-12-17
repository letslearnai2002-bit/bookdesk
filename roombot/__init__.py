"""RoomBot: books meeting rooms. Built with PydanticAI, to show evalkit works with any agent."""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

load_dotenv()
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")

ROOMS = {"Fern": 4, "Oak": 8, "Cedar": 12}  # name: seats
OPEN, CLOSE = 9, 18  # bookings start on the hour, last one at 17:00

INSTRUCTIONS = """You book meeting rooms at Northwind's office. Today is 2026-12-17.
Rooms: Fern (4 seats), Oak (8 seats), Cedar (12 seats). Bookings are one hour, starting on the
hour from 9:00 to 17:00. Check which rooms are free before booking. If the date, time or number
of people is missing, ask for it instead of guessing. Be brief."""


@dataclass
class Office:
    bookings: list[dict] = field(
        default_factory=lambda: [
            {"room": "Oak", "date": "2026-12-18", "hour": 10, "name": "Finance"}
        ]
    )


def model() -> OpenAIChatModel:
    """The same providers as BookDesk, through their OpenAI-compatible endpoints."""
    provider = os.environ.get("BOOKDESK_PROVIDER", "gemini")
    if provider == "ollama":
        name = os.environ.get("ROOMBOT_MODEL", "llama3.2")
        return OpenAIChatModel(
            name, provider=OpenAIProvider(base_url="http://localhost:11434/v1", api_key="ollama")
        )
    name = os.environ.get("ROOMBOT_MODEL", "gemini-3.8-flash")
    base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
    return OpenAIChatModel(
        name, provider=OpenAIProvider(base_url=base_url, api_key=os.environ["GEMINI_API_KEY"])
    )


def free_rooms(ctx: RunContext[Office], date: str, hour: int, people: int) -> str:
    """Rooms with enough seats that are free on DATE (YYYY-MM-DD) at HOUR (9-17)."""
    if not OPEN <= hour < CLOSE:
        return f"Closed at {hour}:00. Bookings start between {OPEN}:00 and {CLOSE - 1}:00."
    taken = {b["room"] for b in ctx.deps.bookings if b["date"] == date and b["hour"] == hour}
    free = [r for r, seats in ROOMS.items() if seats >= people and r not in taken]
    return f"Free for {people} at {hour}:00 on {date}: {', '.join(free) or 'none'}"


def book(ctx: RunContext[Office], room: str, date: str, hour: int, name: str) -> str:
    """Book ROOM on DATE (YYYY-MM-DD) at HOUR (9-17) for NAME."""
    if room not in ROOMS:
        return f"No room called {room}. Rooms: {', '.join(ROOMS)}"
    if not OPEN <= hour < CLOSE:
        return f"Closed at {hour}:00."
    if any(
        b["room"] == room and b["date"] == date and b["hour"] == hour for b in ctx.deps.bookings
    ):
        return f"{room} is already booked at {hour}:00 on {date}."
    ctx.deps.bookings.append({"room": room, "date": date, "hour": hour, "name": name})
    return f"Booked {room} on {date} at {hour}:00 for {name}."


def build(llm=None) -> Agent[Office, str]:
    return Agent(
        llm or model(), deps_type=Office, instructions=INSTRUCTIONS, tools=[free_rooms, book]
    )
