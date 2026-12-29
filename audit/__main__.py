"""Check the checker: people grade 50 runs by hand, without seeing what NeMo Gym's checker said.

  python -m audit sheet     # make audit/sheet.html (the runs in audit/key.csv, or new ones the first time)
  python -m audit score     # compare audit/answers/*.csv with the checker, into audit/results.md
"""

import argparse
import csv
import hashlib
import json
import random
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

from analysis.names import ENVS
from analysis.stats import kappa, wilson
from judge.edits import choose
from judge.trajectories import load_gym, read_disputed, read_jsonl
from viewer.page import page, shown, write

HERE = Path(__file__).parent
OFFICE, MATHS = "workplace_assistant", "math_advanced_calculations"
SIZE = {(OFFICE, False): 13, (OFFICE, True): 12, (MATHS, False): 12, (MATHS, True): 13}  # 25 failed, 25 passed
ABOUT = ("A sheet for checking 50 AI agent runs by hand. It shows one run at a time: the task, what the agent did and "
         "what it said. A person marks each run as pass, fail or can't tell, and saves the answers as a file.")


def load_runs(rollouts: Path, disputed: Path) -> dict[str, dict]:
    kinds = read_disputed(disputed)
    return {t["id"]: {**t, "disputed": kinds.get(t["id"])} for path in sorted(rollouts.glob("*__*.jsonl"))
            for t in load_gym(path, *path.stem.split("__", 1))}


def pick(runs: list[dict], seed: int = 0) -> list[dict]:
    """Runs with a clear expected answer, on as many tasks and agents as possible, in a mixed order."""
    chosen = [t for (env, passed), n in SIZE.items()
              for t in choose([r for r in runs if (r["env"], r["passed"]) == (env, passed)], n, seed)]
    random.Random(seed).shuffle(chosen)
    return chosen


def sheet_data(chosen: list[dict]) -> dict:
    runs = [shown(t) for t in chosen]
    return {"sheet": hashlib.sha256(json.dumps(runs, sort_keys=True).encode()).hexdigest()[:8], "runs": runs}


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def in_key(runs: dict[str, dict], key: Path) -> list[dict]:
    chosen = []
    for row in read_csv(key):
        run = runs.get(row["id"])
        if run is None or str(run["passed"]) != row["passed"]:
            raise SystemExit(f"{row['id']} in {key} is missing from the rollouts, or its result changed.")
        chosen.append(run)
    return chosen


def make_sheet(runs: dict[str, dict], key: Path, out: Path) -> str:
    if key.exists():  # people may have started, so the runs and their numbers stay
        chosen = in_key(runs, key)
    else:
        chosen = pick(list(runs.values()))
        with open(key, "w", encoding="utf-8", newline="") as f:
            rows = csv.writer(f, lineterminator="\n")
            rows.writerow(["run", "id", "passed"])
            rows.writerows([n, t["id"], t["passed"]] for n, t in enumerate(chosen, 1))
    data = sheet_data(chosen)
    write(out, page("Hand check of 50 runs", ABOUT, HERE / "sheet.js", data))
    return f"{len(chosen)} runs, {len({(t['env'], t['task_id']) for t in chosen})} tasks, sheet {data['sheet']}: {out}"


# Scoring

SAYS = {"pass": True, "fail": False, "unsure": None}


def read_answers(folder: Path, sheet: str, size: int) -> dict[str, dict[int, dict]]:
    people = {}
    for path in sorted(folder.glob("*.csv")):
        given = {}
        for row in read_csv(path):
            number = int(row["run"])
            if row["sheet"] != sheet:
                raise SystemExit(f"{path} was filled in on another version of the sheet ({row['sheet']}, not {sheet}).")
            if number in given or not 1 <= number <= size:
                raise SystemExit(f"{path}: run {number} is there twice or is not on the sheet.")
            if row["answer"]:
                given[number] = {"said": SAYS[row["answer"]], "note": row["note"]}
        people[path.stem.removeprefix("hand-check-")] = given
    return people


def vote(answers: list[bool | None]) -> bool | None:
    yes, no = answers.count(True), answers.count(False)
    return None if yes == no else yes > no


def agree(pairs: list[tuple[bool | None, bool]]) -> dict:
    """How often one side's answers match the other's. "Can't tell" is counted but never as a match or a miss."""
    sure = [(a, b) for a, b in pairs if a is not None and b is not None]
    count = lambda a, b: sum(p == (a, b) for p in sure)  # noqa: E731
    table = [count(True, True), count(True, False), count(False, True), count(False, False)]
    return {"unsure": len(pairs) - len(sure), "hits": table[0] + table[3], "of": len(sure),
            "passed": (table[0], table[0] + table[2]), "failed": (table[3], table[3] + table[1]),
            "kappa": float(kappa(*map(np.float64, table))) if sure else float("nan")}


def share(hits: int, of: int) -> str:
    if not of:
        return "–"
    low, high = wilson(hits, of)
    return f"{hits} of {of} ({low:.0%} to {high:.0%})"


def number(x: float) -> str:
    return "–" if x != x else f"{x:.2f}"


def expected(task: dict) -> str:
    truth = task["ground_truth"]
    if isinstance(truth, str):
        return "the tools return " + ", ".join(map(str, json.loads(truth)))
    calls = [f"{c['name']}({', '.join(f'{k}={v}' for k, v in json.loads(c['arguments']).items())})" for c in truth]
    return "; ".join(calls) or "no change"


def report(chosen: list[dict], people: dict[str, dict[int, dict]], tasks: dict[tuple[str, str], dict]) -> str:
    truth = {n: t["passed"] for n, t in enumerate(chosen, 1)}
    said = {who: {n: a["said"] for n, a in given.items()} for who, given in people.items()}
    group = {n: vote([s[n] for s in said.values() if n in s]) for n in truth if any(n in s for s in said.values())}

    lines = ["# Hand check of the ground truth", "",
             "Made by `python -m audit score`. Do not edit by hand; run it again.", "",
             "People graded runs without seeing the checker's result. Brackets are 95% Wilson intervals.", "",
             "| Who | Graded | Can't tell | Agrees with the checker | On passed runs | On failed runs | Kappa |",
             "|---|---|---|---|---|---|---|"]
    rows = [(who, s) for who, s in said.items()] + ([("**Majority**", group)] if len(said) > 1 else [])
    for who, s in rows:
        a = agree([(v, truth[n]) for n, v in s.items()])
        lines.append(f"| {who} | {len(s)} of {len(truth)} | {a['unsure']} | {share(a['hits'], a['of'])} | "
                     f"{share(*a['passed'])} | {share(*a['failed'])} | {number(a['kappa'])} |")

    lines += ["", "Half of these runs failed by design, far more than in the full set. So use the two columns for passed "
              "and failed runs, not the overall share, to say how good the checker is.", "", "## By environment", "",
              "| Environment | Majority agrees with the checker |", "|---|---|"]
    for env in (OFFICE, MATHS):
        a = agree([(v, truth[n]) for n, v in group.items() if chosen[n - 1]["env"] == env])
        lines.append(f"| {ENVS[env]} | {share(a['hits'], a['of'])} |")

    if len(said) > 1:
        lines += ["", "## Between people", "", "| Pair | Same answer | Kappa |", "|---|---|---|"]
        for one, two in combinations(said, 2):
            a = agree([(said[one][n], said[two][n]) for n in said[one] if n in said[two]])
            lines.append(f"| {one} and {two} | {share(a['hits'], a['of'])} | {number(a['kappa'])} |")

    word = {True: "pass", False: "fail", None: "can't tell"}
    odd = [n for n, v in group.items() if v != truth[n]]
    lines += ["", f"## Runs to discuss: {len(odd)}", "",
              "Here most people did not agree with the checker. Look at each one together and write down who was right. "
              "Do not change the answers themselves." if odd else "Most people agreed with the checker on every run."]
    for n in odd:
        run = chosen[n - 1]
        lines += ["", f"### Run {n}: checker {word[truth[n]]}, people {word[group[n]]}", "", f"`{run['id']}`", "",
                  f"- Task: {' '.join(run['task'].split())}",
                  f"- Expected: {expected(tasks[run['env'], run['task_id']])}"]
        lines += [f"- {who}: {word[given[n]['said']]}" + (f" – {' '.join(given[n]['note'].split())}" if given[n]["note"] else "")
                  for who, given in people.items() if n in given]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m audit", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["sheet", "score"])
    parser.add_argument("--rollouts", type=Path, default=Path("data/rollouts/main"))
    parser.add_argument("--disputed", type=Path, default=Path("data/disputed.csv"))
    parser.add_argument("--tasks", type=Path, default=Path("collect/tasks/main.jsonl"))
    parser.add_argument("--folder", type=Path, default=HERE, help="where key.csv, sheet.html and answers/ are")
    args = parser.parse_args()

    runs, key = load_runs(args.rollouts, args.disputed), args.folder / "key.csv"
    if args.command == "sheet":
        print(make_sheet(runs, key, args.folder / "sheet.html"))
        return 0
    chosen = in_key(runs, key)
    people = read_answers(args.folder / "answers", sheet_data(chosen)["sheet"], len(chosen))
    if not people:
        print(f"No answers yet. Put the saved files in {args.folder / 'answers'}", file=sys.stderr)
        return 2
    tasks = {(t["env"], str(t["id"])): t for t in read_jsonl(args.tasks)}
    write(args.folder / "results.md", report(chosen, people, tasks))
    for who, given in people.items():
        print(f"{who}: {len(given)} of {len(chosen)} runs graded")
    print(f"Wrote {args.folder / 'results.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
