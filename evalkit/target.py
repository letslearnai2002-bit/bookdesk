"""What evalkit needs from any agent (a function from Case to Output), and what a grader returns."""

from dataclasses import dataclass, field


@dataclass
class Output:
    answer: str
    steps: list[dict] = field(default_factory=list)  # each: {"tool", "args", "result"}
    state: dict = field(default_factory=dict)  # anything to check afterwards, e.g. refunds
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = ""  # for the cost; see evalkit/prices.py


@dataclass
class Grade:
    name: str
    passed: bool
    reason: str = ""
