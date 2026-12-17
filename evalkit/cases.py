"""Test cases: one JSON object per line (see datasets/build_cases.py for the fields)."""

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Case:
    id: str
    input: str
    expect: dict = field(default_factory=dict)
    difficulty: str = ""
    tags: list[str] = field(default_factory=list)
    quick: bool = False


def load(path: str | Path) -> list[Case]:
    cases = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                cases.append(Case(**json.loads(line)))
            except (json.JSONDecodeError, TypeError) as e:
                raise ValueError(f"{path} line {n}: {e}") from e
    ids = [c.id for c in cases]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"{path}: duplicate ids {sorted(duplicates)}")
    return cases
