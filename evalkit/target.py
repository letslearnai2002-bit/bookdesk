"""What evalkit needs from any agent: a function that takes a Case and returns an Output."""

from dataclasses import dataclass, field


@dataclass
class Output:
    answer: str
    steps: list[dict] = field(default_factory=list)  # each: {"tool", "args", "result"}
    state: dict = field(default_factory=dict)  # anything to check afterwards, e.g. refunds
    input_tokens: int = 0
    output_tokens: int = 0
