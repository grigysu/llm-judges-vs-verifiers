"""List maths runs that passed by luck: ../data/lucky.csv.

  uv run --project collect python collect/lucky.py

The checker passes a run if every expected value appears somewhere among the tool results. So an
agent can get an expression wrong and still pass, when another calculation happens to return the
same number. Run this again whenever new rollouts arrive. Like disputed.py, the rule looks only at
tasks and runs, never at what a judge said.

For every expression a task asks for, one of these is true of a passed run:
- worked out: its last operation was called with the right inputs. A minus sign may be missing,
  because these calculators return a negated number unchanged.
- other way:  the same operation gave the right value from other inputs, in a call that was not
              needed for anything else, such as sin(-x) for sin(x). The answer is still right.
- lucky:      the value only comes from calls that work out something else.
A run is a lucky pass if at least one expression is lucky.
"""

import gym_windows  # noqa: F401, I001

import ast
import csv
import json
import math
from collections import Counter
from pathlib import Path

from disputed import disputed_run, disputed_task, expected, expressions, ordinary_value, question, read

ROOT = Path(__file__).resolve().parent.parent
OPERATION = {ast.Add: "add", ast.Sub: "subtract", ast.Mult: "multiply", ast.Div: "divide", ast.Pow: "power"}
EITHER_ORDER = {"add", "multiply"}


def without_minus(node):
    while isinstance(node, ast.UnaryOp):
        node = node.operand
    return node


def step(node) -> tuple[str, list[float]]:
    """The last call that works out this part of an expression: its tool and inputs."""
    inside = without_minus(node)
    if isinstance(inside, ast.Constant):  # only the minus sign itself is left to work out, as in -(6.0)
        return "negate", [float(inside.value)]
    node = inside
    if isinstance(node, ast.Name):
        return node.id, []
    if isinstance(node, ast.BinOp):
        return OPERATION[type(node.op)], [ordinary_value(node.left), ordinary_value(node.right)]
    return node.func.id, [ordinary_value(a) for a in node.args]


def parts(node) -> list[tuple[str, list[float]]]:
    """Every call that the task needs for this expression."""
    needed = [step(n) for n in ast.walk(node) if isinstance(n, (ast.BinOp, ast.Call))
              or (isinstance(n, ast.Name) and n.id == "pi")]
    signs = [("negate", [ordinary_value(n.operand)]) for n in ast.walk(node) if isinstance(n, ast.UnaryOp)]
    return needed + signs


def calls(run: dict) -> list[tuple[str, list[float], float]]:
    """The tool calls that returned a number: tool, inputs, result."""
    asked, done = {}, []
    for item in run["response"]["output"]:
        if item["type"] == "function_call":
            asked[item["call_id"]] = item
        elif item["type"] == "function_call_output":
            call = asked[item["call_id"]]
            try:
                done.append((call["name"], [float(v) for v in json.loads(call["arguments"]).values()],
                             float(json.loads(item["output"])["solution"])))
            except (ValueError, KeyError, TypeError):
                pass
    return done


def same(call: tuple, wanted: tuple) -> bool:
    (tool, inputs, _), (name, values) = call, wanted
    if tool != name or len(inputs) != len(values):
        return False
    close = lambda xs: all(math.isclose(x, v, rel_tol=1e-9) for x, v in zip(xs, values))  # noqa: E731
    return close(inputs) or (name in EITHER_ORDER and close(inputs[::-1]))


def how(task: dict, run: dict) -> list[tuple[str, float, str]]:
    """For each expression of a passed run: the expression, its expected value, and how it was reached."""
    trees = [ast.parse(e, mode="eval").body for e in expressions(question(task))]
    needed, done, found = [p for t in trees for p in parts(t)], calls(run), []
    for text, tree, value in zip(expressions(question(task)), trees, expected(task)):
        last = step(tree)
        gave = [c for c in done if c[2] == value]
        if any(same(c, last) for c in gave):
            way = "worked out"
        elif any(c[0] == last[0] and not any(same(c, p) for p in needed) for c in gave):
            way = "other way"
        else:
            way = "lucky"
        found.append((text, value, way))
    return found


def lucky(task: dict, run: dict) -> list[tuple[str, float]]:
    return [(text, value) for text, value, way in how(task, run) if way == "lucky"]


def main() -> None:
    tasks = {t["id"]: t for t in read(ROOT / "collect" / "tasks" / "main.jsonl")
             if t["env"] == "math_advanced_calculations"}
    rows, passed, ways = [], Counter(), Counter()
    for path in sorted((ROOT / "data" / "rollouts" / "main").glob("math_advanced_calculations__*.jsonl")):
        env, agent = path.stem.split("__", 1)
        for run in read(path):
            task = tasks[run["id"]]
            if run["reward"] < 1 or disputed_task(task) or disputed_run(task, run):
                continue
            passed[agent] += 1
            ways.update(way for *_, way in how(task, run))
            rows += [{"id": f"{env}:{run['id']}:{agent}", "expression": text, "expected": value}
                     for text, value in lucky(task, run)]
    with open(ROOT / "data" / "lucky.csv", "w", encoding="utf-8", newline="") as f:
        out = csv.DictWriter(f, ["id", "expression", "expected"], lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    runs = {r["id"] for r in rows}
    print(f"{sum(passed.values())} clear maths runs passed, {len(runs)} of them by luck. "
          + ", ".join(f"{a} {sum(i.endswith(':' + a) for i in runs)} of {n}" for a, n in passed.items()))
    print("Expressions: " + ", ".join(f"{n} {way}" for way, n in ways.most_common()))


if __name__ == "__main__":
    main()
