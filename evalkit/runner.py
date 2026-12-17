"""Run cases against a target: a few at a time, with a cache, and errors recorded, not raised."""

import hashlib
import json
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

from evalkit import graders, prices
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
    retried: bool = False

    @property
    def passed(self) -> bool:
        return not self.error and all(g.passed for g in self.grades)

    @property
    def skipped(self) -> bool:
        return self.error == SKIPPED

    @property
    def cost(self) -> float | None:
        if self.output is None or self.cached:
            return 0.0
        return prices.cost(self.output.model, self.output.input_tokens, self.output.output_tokens)


SKIPPED = "skipped: the cost cap was reached"


class Budget:
    """Stops starting new cases once the spend reaches the cap. Cases already running finish,
    so a run can go over by up to `workers` cases."""

    def __init__(self, cap: float | None):
        self.cap = cap
        self.spent = 0.0
        self.lock = threading.Lock()

    def allows(self) -> bool:
        return self.cap is None or self.spent < self.cap

    def add(self, dollars: float | None) -> None:
        with self.lock:
            self.spent += dollars or 0.0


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
    budget: Budget | None = None,
) -> list[Result]:
    cache = Cache(cache_dir)
    budget = budget or Budget(None)

    def one(job: tuple[Case, int]) -> Result:
        case, n = job
        start = time.perf_counter()
        output = cache.get(case, version, n)
        cached = output is not None
        if not cached:
            if not budget.allows():
                return Result(case, n, None, error=SKIPPED)
            try:
                output = target(case)
            except Exception as e:  # a crash is a failed case, not a failed run
                return Result(case, n, None, error=f"{type(e).__name__}: {e}",
                              seconds=time.perf_counter() - start)  # fmt: skip
            cache.put(case, version, n, output)
        result = Result(case, n, output, grade(case, output),
                        seconds=time.perf_counter() - start, cached=cached)  # fmt: skip
        budget.add(result.cost)
        return result

    jobs = [(case, n) for case in cases for n in range(repeats)]
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(one, jobs))


def retry_failed(results: list[Result], target: Target, **options) -> list[Result]:
    """Run each failed case once more and keep the second result, so one unlucky answer does not
    fail the build. A case that fails twice is a real failure."""
    failed = [r for r in results if not r.passed and not r.skipped]
    if not failed:
        return results
    again = run([r.case for r in failed], target, repeats=1, cache_dir=None, **options)
    second = {(r.case.id, r.run): a for r, a in zip(failed, again, strict=True)}
    out = []
    for r in results:
        if (r.case.id, r.run) in second:
            retry = second[(r.case.id, r.run)]
            retry.run, retry.retried = r.run, True
            out.append(retry)
        else:
            out.append(r)
    return out
