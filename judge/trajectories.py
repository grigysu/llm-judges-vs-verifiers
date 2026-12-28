"""Turn NeMo Gym rollouts into plain trajectories that a judge can read."""

import csv
import json
from collections import Counter
from pathlib import Path


def read_jsonl(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path: str | Path, rows: list[dict]) -> None:
    """Write through a temporary file, so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    temp.replace(path)


def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(part.get("text") or "" for part in content or [])


def from_gym(row: dict, env: str, agent: str, task_id) -> dict:
    """Keep the task, tool calls, results and final message.

    Hidden reasoning is dropped, and the agent's name stays out of everything the
    judge sees.
    """
    request = row["responses_create_params"]
    messages = request["input"]
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    system = [request.get("instructions") or ""]
    system += [_text(m.get("content")) for m in messages if m.get("role") in ("system", "developer")]

    steps, by_call, final = [], {}, ""
    for item in row["response"]["output"]:
        kind = item["type"]
        if kind == "function_call":
            step = {"tool": item["name"], "arguments": item["arguments"], "output": None}
            steps.append(step)
            by_call[item["call_id"]] = step
        elif kind == "function_call_output":
            by_call[item["call_id"]]["output"] = _text(item["output"])
        elif kind == "message":
            final = _text(item["content"])

    return {
        "id": f"{env}:{task_id}:{agent}",
        "env": env,
        "agent": agent,
        "task_id": str(task_id),
        "instructions": "\n".join(s for s in system if s),
        "task": "\n".join(_text(m.get("content")) for m in messages if m.get("role") == "user"),
        "tools": [{"name": t["name"], "description": t.get("description") or ""} for t in request.get("tools") or []],
        "steps": steps,
        "final_message": final,
        "passed": float(row["reward"]) >= 1.0,
        "final_state": row.get("final_state"),
    }


def _task_id(row: dict):
    """Never guess from the line number: rollouts finish in any order, so runs of
    different tasks would be compared as if they were the same task."""
    for key in ("id", "_ng_task_index"):
        if row.get(key) is not None:
            return row[key]
    raise ValueError("a rollout has no task id; save the task's id with it when collecting")


def read_disputed(path: str | Path) -> dict[str, str]:
    """Runs whose expected answer is disputed, from collect/disputed.py: trajectory id -> kind."""
    if not Path(path).exists():
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        return {row["id"]: row["kind"] for row in csv.DictReader(f)}


def load_gym(path: str | Path, env: str, agent: str) -> list[dict]:
    rows = read_jsonl(path)
    trajectories = [from_gym(r, env, agent, _task_id(r)) for r in rows]
    repeated = [i for i, n in Counter(t["id"] for t in trajectories).items() if n > 1]
    if repeated:
        raise ValueError(f"{path}: trajectory ids are not unique, for example {repeated[0]}")
    return trajectories
