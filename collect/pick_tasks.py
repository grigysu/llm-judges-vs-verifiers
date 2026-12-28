"""Choose the main tasks once, so everyone runs the same ones: tasks/main.jsonl.

  uv run python pick_tasks.py

The pilot (tasks/pilot.jsonl) and a probe of harder tasks (tasks/probe.jsonl) came first. Claude
agents passed 37 of 40 pilot runs, too many to judge the judges, so the main set is harder.
Tasks already used there are left out.

`workplace_assistant` tasks come from NVIDIA's validation file. The public file for
`math_advanced_calculations` is not in Gym's format: it gives each answer as an expression
such as cos(radians=3.0). We work those out with Gym's own altered calculators.
"""

import gym_windows  # noqa: F401, I001

import ast
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq
import resources_servers
from huggingface_hub import hf_hub_download
from resources_servers.math_advanced_calculations import math_advanced_calculations_tools as calculators

TASKS = Path(__file__).parent / "tasks"
WORKPLACE = ("nvidia/Nemotron-RL-agent-workplace_assistant", "validation.jsonl",
             "3a970327bcd9aea3849d40787ce75f40f26d0546")
MATH = ("nvidia/Nemotron-RL-math-advanced_calculations", "data/train-00000-of-00001.parquet",
        "60bb80810df5b9ce6b99daa35350403788c851b9")
SEED = 2026
PER_ENV = 70  # all agents share the tasks, so the number of tasks decides how sure the results are
MATH_SIZES = range(3, 19)  # calculations per task; an even spread, to measure the effect of run length


def download(repo, name, revision):
    return hf_hub_download(repo, name, repo_type="dataset", revision=revision)


def read(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def work_out(node) -> float:
    """The value of an expression like add(a=1.0, b=sin(radians=2.0)) in Gym's altered universe."""
    if isinstance(node, ast.Expression):
        return work_out(node.body)
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -work_out(node.operand)
    if isinstance(node, ast.Call):
        return getattr(calculators, node.func.id)(**{k.arg: work_out(k.value) for k in node.keywords})
    raise ValueError(f"unexpected expression: {ast.dump(node)}")


def answers(expressions: str) -> list[float]:
    return [work_out(ast.parse(part.strip(), mode="eval")) for part in expressions.split(";")]


def changes(row: dict) -> int:
    """How many changes a workplace task needs."""
    truth = row["ground_truth"]
    return len(json.loads(truth) if isinstance(truth, str) else truth)


def template(row: dict) -> str:
    """Tasks are filled-in templates; the first words show which."""
    text = row["responses_create_params"]["input"][-1]["content"]
    return " ".join(re.sub(r"[^a-z ]", "", text.lower()).split()[:4])


def workplace_tasks(rng, used: set) -> list[dict]:
    """14 per category, preferring tasks with more changes but few of the same template. Tasks
    that need no change are left out: doing nothing would pass them."""
    groups = defaultdict(list)
    for row in read(download(*WORKPLACE)):
        if row["id"] not in used and changes(row):
            groups[row["category"]].append(row)
    picked = []
    for category in sorted(groups):
        rows, seen = groups[category], Counter()
        rng.shuffle(rows)
        for _ in range(PER_ENV // len(groups)):
            best = min(rows, key=lambda r: 1.5 * seen[template(r)] - min(changes(r), 6))
            rows.remove(best)
            seen[template(best)] += 1
            picked.append(best)
    return picked


def math_tasks(rng, used: set) -> list[dict]:
    """Tasks that ask for a bare number are left out: the checker fails an agent that just
    states it, which no judge could guess."""
    example = Path(next(iter(resources_servers.__path__))) / "math_advanced_calculations" / "data" / "example.jsonl"
    tools = read(example)[0]["responses_create_params"]["tools"]
    by_size = defaultdict(list)
    for i, row in enumerate(pq.read_table(download(*MATH)).to_pylist()):
        size = row["ground_truth"].count("(")
        if i in used or size not in MATH_SIZES or not all("(" in p for p in row["ground_truth"].split(";")):
            continue
        try:
            truth = answers(row["ground_truth"])
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            continue
        if any(isinstance(v, complex) or abs(v) > 1e9 for v in truth):
            continue
        by_size[size].append({
            "id": i, "ground_truth": json.dumps(truth), "depth": row["max_depth"], "breadth": row["breadth"],
            "calculations": size,
            "responses_create_params": {"input": [{"role": "user", "content": row["prompt"]}], "tools": tools,
                                        "parallel_tool_calls": False, "temperature": 1.0}})
    sizes = list(MATH_SIZES)
    counts = Counter(sizes[i % len(sizes)] for i in range(PER_ENV))
    return [row for size, n in counts.items() for row in rng.sample(by_size[size], n)]


def main() -> None:
    rng = random.Random(SEED)
    used = {(r["env"], r["id"]) for name in ("pilot", "probe") for r in read(TASKS / f"{name}.jsonl")}
    rows = []
    for env, picker in (("workplace_assistant", workplace_tasks), ("math_advanced_calculations", math_tasks)):
        for row in sorted(picker(rng, {i for e, i in used if e == env}), key=lambda r: r["id"]):
            row.pop("agent_ref", None)
            rows.append({"env": env, **row})
    with open(TASKS / "main.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    print(f"{len(rows)} main tasks")


if __name__ == "__main__":
    main()
