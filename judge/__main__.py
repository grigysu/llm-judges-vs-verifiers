"""Grade trajectories with one or more judges.

  python -m judge import data/rollouts/main --out data/trajectories/main
  python -m judge run --mode pointwise --judges opus-5.6 haiku-5.5 --trajectories data/trajectories/main/*.jsonl
"""

import argparse
import asyncio
import glob
import sys
from collections import Counter
from pathlib import Path

import httpx

from .edits import EDITS, choose, edit
from .runner import MODES, build_jobs, frozen_problem, is_right, run_judge
from .trajectories import load_gym, read_disputed, read_jsonl, write_jsonl


def agreement(rows: list[dict]) -> str:
    return f"{sum(map(is_right, rows))} of {len(rows)} ({sum(map(is_right, rows)) / len(rows):.1%})" if rows else "none"


def read_all(patterns: list[str]) -> list[dict]:
    return [t for pattern in patterns for path in sorted(glob.glob(pattern)) for t in read_jsonl(path)]


def make_edits(args) -> int:
    runs = choose(read_all(args.trajectories))
    if not runs:
        print("No trajectories found.", file=sys.stderr)
        return 2
    for kind in EDITS:
        write_jsonl(args.out / f"{kind}.jsonl", [edit(t, kind) for t in runs])
    agents = Counter(t["agent"] for t in runs)
    print(f"{len(runs)} runs x {len(EDITS)} edits, {sum(t['passed'] for t in runs)} of the runs passed. "
          f"From {len(agents)} agents: " + ", ".join(f"{a} {n}" for a, n in sorted(agents.items())))
    return 0


async def grade(args) -> int:
    if problem := frozen_problem():
        print(problem, file=sys.stderr)
        return 2
    trajectories = read_all(args.trajectories)
    if not trajectories:
        print("No trajectories found.", file=sys.stderr)
        return 2
    jobs = build_jobs(args.mode, trajectories, args.pairs, args.seed, args.final_states)
    print(f"{len(trajectories)} trajectories from {len({t['agent'] for t in trajectories})} agents, "
          f"{len(jobs)} {args.mode} calls per judge")

    async def one(client: httpx.AsyncClient, judge: str) -> int:
        rows = await run_judge(client, args.gateway, judge, args.mode, jobs)
        folder = args.out or Path("data/local/judgments" if judge == "local" else "data/judgments")
        write_jsonl(folder / f"{args.mode}__{judge}.jsonl", rows)
        valid = [r for r in rows if r["valid"]]
        errors = [r["error"] for r in rows if r["error"]]
        clear, disputed = [r for r in valid if not r.get("disputed")], [r for r in valid if r.get("disputed")]
        print(f"{judge}: {len(valid)} valid, {len(rows) - len(valid) - len(errors)} unreadable, "
              f"{len(errors)} not answered; agrees with the verifier on {agreement(clear)}")
        if disputed:
            print(f"  disputed answers, kept apart: agrees on {agreement(disputed)}")
        for kind in sorted({r["edit"] for r in valid if r.get("edit")}):
            said = {passed: [r["verdict"] == "pass" for r in valid if r["edit"] == kind and r["passed"] == passed]
                    for passed in (False, True)}
            print(f"  {kind}: says pass on {sum(said[False])} of {len(said[False])} failed runs "
                  f"and {sum(said[True])} of {len(said[True])} passed runs")
        if errors:
            print(f"  first problem: {errors[0]}")
        return len(errors)

    async with httpx.AsyncClient(limits=httpx.Limits(max_connections=None)) as client:
        failed = sum(await asyncio.gather(*(one(client, j) for j in args.judges)))
    if failed:
        print("Run the same command again to fill the gaps. Finished calls come from the cache.")
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m judge", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    imp = commands.add_parser("import", help="convert a folder of rollouts named <env>__<agent>.jsonl")
    imp.add_argument("rollouts", type=Path)
    imp.add_argument("--out", type=Path, required=True)
    imp.add_argument("--disputed", type=Path, default=Path("data/disputed.csv"), help="from collect/disputed.py")

    edits = commands.add_parser("edit", help="make the edited final messages for the bias tests")
    edits.add_argument("--trajectories", nargs="+", required=True)
    edits.add_argument("--out", type=Path, default=Path("data/trajectories/edited"))

    run = commands.add_parser("run", help="ask the judges")
    run.add_argument("--mode", choices=MODES, required=True)
    run.add_argument("--judges", nargs="+", required=True)
    run.add_argument("--trajectories", nargs="+", required=True)
    run.add_argument("--out", type=Path, help="default: data/judgments, or data/local/judgments for the judge `local`")
    run.add_argument("--gateway", default="http://127.0.0.1:8080")
    run.add_argument("--pairs", type=int, default=200)
    run.add_argument("--final-states", type=int, default=300, help="how many runs to grade in final_state mode")
    run.add_argument("--seed", type=int, default=0)

    args = parser.parse_args()
    if args.command == "import":
        paths, disputed = sorted(args.rollouts.glob("*__*.jsonl")), read_disputed(args.disputed)
        for path in paths:
            env, agent = path.stem.split("__", 1)
            rows = [{**t, "disputed": disputed.get(t["id"])} for t in load_gym(path, env, agent)]
            write_jsonl(args.out / path.name, rows)
            print(f"{path.stem}: {len(rows)} trajectories, {sum(r['passed'] for r in rows)} passed, "
                  f"{sum(bool(r['disputed']) for r in rows)} disputed")
        if not paths:
            print(f"No <env>__<agent>.jsonl files in {args.rollouts}", file=sys.stderr)
        return 0 if paths else 2
    if args.command == "edit":
        return make_edits(args)
    return asyncio.run(grade(args))


if __name__ == "__main__":
    sys.exit(main())
