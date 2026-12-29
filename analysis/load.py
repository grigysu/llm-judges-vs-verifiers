"""Read verdicts and the runs they are about, and refuse to mix up different sets."""

import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from judge.trajectories import load_gym, read_disputed, read_jsonl


@dataclass
class Data:
    runs: dict[str, dict]  # run id -> task, agent, passed, steps, disputed
    grades: list[dict]     # one line per pass/fail verdict: mode, judge, run, edit, said, confidence
    picks: list[dict]      # one line per pairwise answer: judge, pair, task, winner, correct
    unanswered: list[dict]

    @property
    def tasks(self) -> list[tuple[str, str]]:
        return [r["task"] for r in self.runs.values()]

    def judges(self, mode: str | None = None) -> list[str]:
        rows = self.grades + self.picks
        return sorted({r["judge"] for r in rows if mode in (None, r["mode"])}, key=judge_order)

    def graded(self, mode: str, judge: str, edit: str | None = None, disputed: bool = False) -> dict[str, dict]:
        """Run id -> verdict, with what we know about the run. Disputed answers only on request."""
        return {g["run"]: {**self.runs[g["run"]], **g} for g in self.grades
                if (g["mode"], g["judge"], g["edit"]) == (mode, judge, edit)
                and bool(self.runs[g["run"]]["disputed"]) == disputed}


ORDER = ["opus-5.6", "haiku-5.5", "qwen", "lightning"]


def judge_order(judge: str) -> tuple[int, str]:
    return (ORDER.index(judge) if judge in ORDER else len(ORDER), judge)


def verdict_folders(name: str) -> list[Path]:
    """Where the verdicts of a set are: the main ones lie directly in data/judgments."""
    top = Path("data/judgments")
    return [top, top / "edited"] if name == "main" else [top / name]


def load_runs(rollouts: Path, disputed: Path) -> dict[str, dict]:
    kinds, runs = read_disputed(disputed), {}
    for path in sorted(Path(rollouts).glob("*__*.jsonl")):
        env, agent = path.stem.split("__", 1)
        for t in load_gym(path, env, agent):
            runs[t["id"]] = {"task": (env, t["task_id"]), "env": env, "agent": agent, "passed": t["passed"],
                             "steps": len(t["steps"]), "disputed": kinds.get(t["id"])}
    if not runs:
        raise SystemExit(f"No <env>__<agent>.jsonl files in {rollouts}")
    return runs


def load(verdicts: list[Path], rollouts: Path, disputed: Path) -> Data:
    data = Data(load_runs(rollouts, disputed), [], [], [])
    seen = Counter()
    for path in [p for folder in verdicts for p in sorted(Path(folder).glob("*__*.jsonl"))]:
        for row in read_jsonl(path):
            pairwise = row["mode"] == "pairwise"
            about = row["id"].split("|") if pairwise else [row.get("original") or row["id"]]
            for run in about:
                if run not in data.runs:
                    raise SystemExit(f"{path}: there is no run {run} in {rollouts}. Do these verdicts belong to it?")
            if not pairwise and row["passed"] != data.runs[about[0]]["passed"]:
                raise SystemExit(f"{path}: {about[0]} has another result in {rollouts}. The verdict is out of date.")
            key = (row["mode"], row["judge"], row["id"], row.get("correct"))
            seen[key] += 1
            if seen[key] > 1:
                raise SystemExit(f"{path}: {key} was graded twice")
            if row.get("error"):  # the call failed, so there is no verdict to count
                data.unanswered.append(row)
            elif pairwise:
                if not any(data.runs[r]["disputed"] for r in about):
                    data.picks.append({"mode": "pairwise", "judge": row["judge"], "pair": row["id"],
                                       "task": (row["env"], row["task_id"]), "env": row["env"],
                                       "winner": row["winner"] if row["valid"] else None, "correct": row["correct"]})
            else:
                data.grades.append({"mode": row["mode"], "judge": row["judge"], "run": about[0],
                                    "edit": row.get("edit"), "said": row["verdict"] == "pass" if row["valid"] else None,
                                    "confidence": row["confidence"] / 100 if row["valid"] else None})
    if not data.grades and not data.picks:
        raise SystemExit("No verdicts found in " + ", ".join(map(str, verdicts)))
    return data


def load_costs(folder: Path) -> list[dict]:
    """The shared cost tables: one line for each way of judging and judge."""
    rows = []
    for path in sorted(Path(folder).glob("*.csv")):
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                paid = int(r["calls"]) - int(r["from_cache"]) - int(r["failed"])
                if r["run"].startswith("judge-") and paid > 0:
                    rows.append({"mode": r["run"].removeprefix("judge-"), "judge": r["model"], "calls": paid,
                                 "prompt_tokens": int(r["prompt_tokens"]),
                                 "completion_tokens": int(r["completion_tokens"]),
                                 "seconds": float(r["model_seconds"]), "usd": float(r["usd"])})
    return rows
