"""python -m evalkit run DATASET --target module:function [--judge] [--repeats N] [--workers N]"""

import argparse
import importlib
import sys

from evalkit import calibrate, cases, compare, graders, judge, report, runner, simulate


def load_target(spec: str):
    """module:function. The module may also define version() and grades(case, output)."""
    module_name, _, function = spec.partition(":")
    module = importlib.import_module(module_name)
    version = getattr(module, "version", lambda: "")()
    extra = getattr(module, "grades", lambda case, output: [])
    return getattr(module, function or "run"), version, extra


def grader(extra, use_judge: bool):
    def grade(case, output):
        grades = graders.grade(case, output) + extra(case, output)
        return grades + (judge.grade(case, output) if use_judge else [])

    return grade


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m evalkit")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a test set against an agent")
    run.add_argument("dataset")
    run.add_argument("--target", default="evals.bookdesk_target:run")
    run.add_argument("--repeats", type=int, default=1)
    run.add_argument("--workers", type=int, default=4, help="calls at once (free tier: 2)")
    run.add_argument("--no-cache", action="store_true")
    run.add_argument("--label", default="")
    run.add_argument("--judge", action="store_true", help="also grade rubrics with the LLM judge")
    run.add_argument("--tag", help="only run cases with this tag")
    run.add_argument("--max-cost", type=float, help="stop starting cases after this many dollars")
    run.add_argument("--retry-failed", action="store_true", help="re-run failed cases once")
    run.add_argument("--min-pass", type=float, help="exit 1 if clearly below this rate (0-1)")
    cal = sub.add_parser("calibrate", help="check the judge against your own labels")
    cal.add_argument("step", choices=["export", "score"])
    cal.add_argument("file", help="a run file (export) or your labelled CSV (score)")
    cmp = sub.add_parser("compare", help="compare two saved runs of the same test set")
    cmp.add_argument("old")
    cmp.add_argument("new")
    conv = sub.add_parser("converse", help="chat with a simulated customer, then judge the chat")
    conv.add_argument("scenarios")
    conv.add_argument("--target", default="evals.bookdesk_target:Session")
    args = parser.parse_args()

    if args.command == "compare":
        print(compare.compare(args.old, args.new))
        return

    if args.command == "converse":
        new_session = load_target(args.target)[0]
        chats = [simulate.converse(s, new_session()) for s in simulate.load(args.scenarios)]
        for chat in chats:
            print(f"\n{'PASS' if chat.passed else 'FAIL'} {chat.scenario.id}")
            print(simulate.transcript(chat.turns))
            for g in chat.grades:
                print(f"  {g.name}: {'ok' if g.passed else 'FAIL'} {g.reason}")
        print(f"\n{sum(c.passed for c in chats)}/{len(chats)} conversations passed")
        return

    if args.command == "calibrate":
        if args.step == "export":
            print(f"wrote {calibrate.export(args.file)} rows to labels.csv; fill in your_label")
        else:
            print(calibrate.describe(calibrate.score(args.file)))
        return

    target, version, extra = load_target(args.target)
    options = {"workers": args.workers, "version": version, "grade": grader(extra, args.judge),
               "budget": runner.Budget(args.max_cost)}  # fmt: skip
    results = runner.run(
        [c for c in cases.load(args.dataset) if not args.tag or args.tag in c.tags],
        target,
        repeats=args.repeats,
        cache_dir=None if args.no_cache else ".evalcache",
        **options,
    )
    if args.retry_failed:
        results = runner.retry_failed(results, target, **options)
    print(report.summary(results))
    print(f"\nsaved {report.save(results, label=args.label)}")
    if args.min_pass is not None:
        ok, message = report.verdict(results, args.min_pass)
        print(message)
        sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
