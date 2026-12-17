"""Run cases against a target: a few at a time, with a cache, and errors recorded, not raised."""

import hashlib
import json
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from evalkit import graders
from evalkit.cases import Case
from evalkit.graders import Grade
from evalkit.target import Output

Target = Callable[[Case], Output]


@dataclass
class Result:
    case: Case
    run: int
    output: Output | None
    grades: list[Grade] = field(default_factory=list)
    error: str = ""
    seconds: float = 0.0
    cached: bool = False

    @property
    def passed(self) -> bool:
        return not self.error and all(g.passed for g in self.grades)


class Cache:
    """Stores each agent output by case, version and run number; grading always re-runs."""

    def __init__(self, folder: str | Path | None):
        self.folder = Path(folder) if folder else None

    def _path(self, case: Case, version: str, run: int) -> Path | None:
        if not self.folder:
            return None
        raw = json.dumps([asdict(case), version, run], sort_keys=True)
        return self.folder / f"{hashlib.sha256(raw.encode()).hexdigest()[:24]}.json"

    def get(self, case: Case, version: str, run: int) -> Output | None:
        path = self._path(case, version, run)
        if path and path.exists():
            return Output(**json.loads(path.read_text(encoding="utf-8")))
        return None

    def put(self, case: Case, version: str, run: int, output: Output) -> None:
        path = self._path(case, version, run)
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(output)), encoding="utf-8")


def run(
    cases: list[Case],
    target: Target,
    *,
    repeats: int = 1,
    workers: int = 4,
    version: str = "",
    cache_dir: str | Path | None = ".evalcache",
    grade: Callable[[Case, Output], list[Grade]] = graders.grade,
) -> list[Result]:
    cache = Cache(cache_dir)

    def one(job: tuple[Case, int]) -> Result:
        case, n = job
        start = time.perf_counter()
        output = cache.get(case, version, n)
        cached = output is not None
        if not cached:
            try:
                output = target(case)
            except Exception as e:  # a crash is a failed case, not a failed run
                return Result(case, n, None, error=f"{type(e).__name__}: {e}",
                              seconds=time.perf_counter() - start)  # fmt: skip
            cache.put(case, version, n, output)
        return Result(case, n, output, grade(case, output),
                      seconds=time.perf_counter() - start, cached=cached)  # fmt: skip

    jobs = [(case, n) for case in cases for n in range(repeats)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, jobs))
