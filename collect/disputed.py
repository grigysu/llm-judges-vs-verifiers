"""List the main runs whose expected answer is disputed: ../data/disputed.csv.

  uv run --project collect python collect/disputed.py

Run it again whenever new rollouts arrive. These runs are graded like all others, but they
get their own table, because a judge that disagrees with the checker here may be right. The
rules look only at tasks and runs, never at what a judge said.

By task, whoever ran it:
- overdue:  the expected answer also counts project tasks due today as overdue.
- powers:   the expected answer groups a ** b ** c from the left. Ordinary maths starts on the right.
By run, only when the checker failed it:
- order:    the right changes, in another order. The checker compares tables row by row.
- rounding: the right values, but different after the ninth digit. The checker wants exact equality.
"""

import gym_windows  # noqa: F401, I001

import ast
import csv
import json
import math
import re
from pathlib import Path

import pandas as pd
import resources_servers
from resources_servers.math_advanced_calculations import math_advanced_calculations_tools as calculators

from final_state import TABLES, replay

ROOT = Path(__file__).resolve().parent.parent
TODAY = "2023-11-30"  # in every workplace task
PROJECT_TASKS = (Path(next(iter(resources_servers.__path__))) / "workplace_assistant" / "csv_data" / "processed"
                 / "project_tasks.csv")
CALCULATOR = {ast.Add: calculators.add, ast.Sub: calculators.subtract, ast.Mult: calculators.multiply,
              ast.Div: calculators.divide, ast.Pow: calculators.power}


def read(path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def question(task: dict) -> str:
    return task["responses_create_params"]["input"][-1]["content"]


def expected(task: dict) -> list:
    truth = task["ground_truth"]
    return json.loads(truth) if isinstance(truth, str) else truth


def ordinary_value(node) -> float:
    """A question's expression with Gym's altered calculators, grouped the way Python and maths do."""
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.Name):
        return calculators.pi()
    if isinstance(node, ast.UnaryOp):
        return calculators.negate(ordinary_value(node.operand))
    if isinstance(node, ast.BinOp):
        return CALCULATOR[type(node.op)](ordinary_value(node.left), ordinary_value(node.right))
    return getattr(calculators, node.func.id)(*[ordinary_value(a) for a in node.args])


def expressions(text: str) -> list[str]:
    """Split "Get me the values for a, b, and c using only ..." at the commas outside brackets."""
    parts, depth, current = [], 0, ""
    for char in re.search(r"values? for (.*) using only", text).group(1):
        depth += (char == "(") - (char == ")")
        if char == "," and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    return [re.sub(r"^\s*and ", "", p).strip() for p in [*parts, current]]


def disputed_task(task: dict) -> str | None:
    if task["env"] == "workplace_assistant":
        due = pd.read_csv(PROJECT_TASKS, dtype=str).set_index("task_id")["due_date"]
        touched = [json.loads(c["arguments"]).get("task_id") for c in expected(task)]
        if "overdue" in question(task).lower() and any(due.get(t) == TODAY for t in touched):
            return "overdue"
        return None
    try:
        ordinary = [ordinary_value(ast.parse(e, mode="eval").body) for e in expressions(question(task))]
    except (ZeroDivisionError, OverflowError, ValueError):
        ordinary = None  # cannot even be worked out the ordinary way
    return None if ordinary == expected(task) else "powers"


def _rows(calls: list[dict]) -> dict:
    """All tables as sorted rows. New emails and events get their id from the order, so ignore ids there."""
    containers, tables = replay(calls), {}
    for title, (container, table, key) in TABLES.items():
        frame = getattr(containers[container], table)
        frame = frame.drop(columns=[key]) if title in ("email", "calendar") else frame
        tables[title] = sorted(str({k: str(v).lower() for k, v in row.items()}) for row in frame.to_dict("records"))
    return tables


def disputed_run(task: dict, run: dict) -> str | None:
    if run["reward"] >= 1:
        return None
    output = run["response"]["output"]
    if task["env"] == "workplace_assistant":
        same = _rows([i for i in output if i["type"] == "function_call"]) == _rows(expected(task))
        return "order" if same else None
    values = []
    for item in output:
        if item["type"] == "function_call_output":
            try:
                values.append(float(json.loads(item["output"])["solution"]))
            except (ValueError, KeyError, TypeError):
                pass
    close = all(any(math.isclose(want, got, rel_tol=1e-9) for got in values) for want in expected(task))
    return "rounding" if close else None


def main() -> None:
    tasks = {(t["env"], t["id"]): t for t in read(ROOT / "collect" / "tasks" / "main.jsonl")}
    kinds = {key: disputed_task(task) for key, task in tasks.items()}
    found = []
    for path in sorted((ROOT / "data" / "rollouts" / "main").glob("*__*.jsonl")):
        env, agent = path.stem.split("__", 1)
        for run in read(path):
            kind = kinds[env, run["id"]] or disputed_run(tasks[env, run["id"]], run)
            if kind:
                found.append({"id": f"{env}:{run['id']}:{agent}", "kind": kind, "passed": run["reward"] >= 1})
    with open(ROOT / "data" / "disputed.csv", "w", encoding="utf-8", newline="") as f:
        table = csv.DictWriter(f, ["id", "kind", "passed"], lineterminator="\n")
        table.writeheader()
        table.writerows(found)
    for kind in ("overdue", "powers", "order", "rounding"):
        rows = [r for r in found if r["kind"] == kind]
        print(f"{kind}: {len(rows)} runs, {len({r['id'].rsplit(':', 1)[0] for r in rows})} tasks, "
              f"{sum(not r['passed'] for r in rows)} failed by the checker")


if __name__ == "__main__":
    main()
