"""A small demo page: watch judges grade agents, then see who was right. Calls no model.

  python -m viewer                      # the main run, into results/main/viewer.html
  python -m viewer --set pilot
  python -m viewer --show ID ID ID      # choose the runs for the talk yourself
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from analysis.load import judge_order, load, verdict_folders
from analysis.names import MODES, judge_name
from judge.trajectories import load_gym, read_disputed, read_jsonl

from .page import HERE, page, shown, write

ABOUT = ("A demo of AI judges grading AI agents. It walks through three real runs: what the agent did, what each judge "
         "said, and what the checker found. Then it shows how often each judge was right, with a list of all runs.")
AGENTS = {"opus-5": "Opus 5", "opus-5.6": "Opus 5.6", "sonnet-5": "Sonnet 5", "sonnet-5.6": "Sonnet 5.6",
          "haiku-5.5": "Haiku 5.5", "qwen": "Qwen4 35B", "bolt": "Nemotron Bolt"}
WAYS = ["pointwise", "rubric", "final_state"]  # the first is the one the demo shows
DOUBT = {
    "overdue": "The expected answer counts tasks due today as overdue. Most people would not.",
    "powers": "The expected answer works out a ** b ** c from the left. Ordinary maths starts on the right.",
    "order": "The changes are right, but in another order than the checker expects.",
    "rounding": "The values are right, but differ far behind the decimal point.",
}
LIMIT = 3000  # characters of one tool answer: enough to read, and it keeps the page small


def load_verdicts(folders: list[Path]) -> dict[str, dict[str, dict[str, list]]]:
    """run id -> way of judging -> judge -> [said pass, confidence, reason]. Edited messages and pairs stay out."""
    found = {}
    for path in [p for folder in folders for p in sorted(folder.glob("*__*.jsonl"))]:
        for r in read_jsonl(path):
            if r["mode"] in WAYS and r["valid"] and not r.get("edit"):
                found.setdefault(r["id"], {}).setdefault(r["mode"], {})[r["judge"]] = [
                    r["verdict"] == "pass", r["confidence"], r["reason"]]
    return found


def right(run: dict) -> list[bool]:
    return [said == run["passed"] for said, *_ in run["verdicts"].get(WAYS[0], {}).values()]


def moments(runs: list[dict]) -> list[str]:
    """Three runs for a talk, short ones first: the judges are right, they disagree, they are all wrong.
    A run with a doubtful expected answer is the best third one, because there the judges may be the ones who are right."""
    judges = max((len(right(r)) for r in runs), default=0)
    graded = sorted((r for r in runs if judges and len(right(r)) == judges),
                    key=lambda r: (len(r["steps"]) + len(r["task"]) / 40, r["id"]))
    clear = [r for r in graded if not r["disputed"]]
    did_something = lambda r: r["env"] == "workplace_assistant" and not r["state"].startswith("Nothing")  # noqa: E731
    wanted = [
        [[r for r in clear if all(right(r)) and not r["passed"]],
         [r for r in clear if all(right(r)) and did_something(r)], [r for r in clear if all(right(r))]],
        [[r for r in clear if len(set(right(r))) == 2 and not r["passed"]], [r for r in clear if len(set(right(r))) == 2]],
        [[r for r in graded if r["disputed"] and not any(right(r))], [r for r in clear if not any(right(r))]],
    ]
    chosen, tasks = [], set()
    for choices in wanted:
        fresh = next((r for some in choices for r in some if r["task"] not in tasks), None)
        if fresh:
            chosen.append(fresh["id"])
            tasks.add(fresh["task"])
    return chosen


def collect(rollouts: Path, folders: list[Path], disputed: Path, show: list[str] | None = None) -> dict:
    verdicts, kinds, runs = load_verdicts(folders), read_disputed(disputed), []
    for path in sorted(rollouts.glob("*__*.jsonl")):
        env, agent = path.stem.split("__", 1)
        for t in load_gym(path, env, agent):
            runs.append({"id": t["id"], "agent": AGENTS.get(agent, agent), "passed": t["passed"],
                         "disputed": kinds.get(t["id"]), "verdicts": verdicts.get(t["id"], {}), **shown(t, LIMIT)})
    if not runs:
        raise SystemExit(f"No <env>__<agent>.jsonl files in {rollouts}")
    known = {r["id"] for r in runs}
    if missing := [i for i in show or [] if i not in known]:
        raise SystemExit(f"There is no run {missing[0]} in {rollouts}")

    score = {}
    for r in runs:
        for judge, (said, *_) in r["verdicts"].get(WAYS[0], {}).items():
            if not r["disputed"]:
                hits = score.setdefault(judge, Counter())
                hits["of"] += 1
                hits["right"] += said == r["passed"]
    judges = sorted({j for r in runs for way in r["verdicts"].values() for j in way}, key=judge_order)
    clear = [r for r in runs if not r["disputed"]]
    return {"runs": runs, "show": show or moments(runs), "judges": [[j, judge_name(j)] for j in judges],
            "ways": [[w, MODES[w]] for w in WAYS], "doubt": DOUBT, "clear": len(clear),
            "failed": sum(not r["passed"] for r in clear),
            "score": [[judge_name(j), score[j]["right"], score[j]["of"]] for j in judges if j in score]}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m viewer", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", default="main", help="folder name in data/rollouts, and in results/")
    parser.add_argument("--show", nargs="+", metavar="ID", help="runs for the talk, for example workplace_assistant:510:haiku-5.5")
    parser.add_argument("--disputed", type=Path, default=Path("data/disputed.csv"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    rollouts, folders = Path("data/rollouts") / args.set, verdict_folders(args.set)
    if any(any(f.glob("*__*.jsonl")) for f in folders):
        load(folders, rollouts, args.disputed)  # stops if verdicts and runs do not belong together
    data = {**collect(rollouts, folders, args.disputed, args.show), "pilot": args.set != "main"}
    out = args.out or Path("results") / args.set / "viewer.html"
    write(out, page("Judging the agents", ABOUT, HERE / "demo.js", data))
    print(f"{len(data['runs'])} runs, {len(data['judges'])} judges, {out.stat().st_size / 1e6:.1f} MB: {out}")
    print("For the talk: " + (", ".join(data["show"]) or "nothing yet, because no judge has graded these runs"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
