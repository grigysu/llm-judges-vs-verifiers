"""Runs the real Gym agent, tools and verifiers against a pretend model. No key, no internet.

  uv run pytest
"""

import gym_windows  # noqa: F401, I001

import json
import subprocess
import sys
import threading
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI, Request

from disputed import disputed_run, disputed_task
from final_state import final_state

HERE = Path(__file__).parent
TASKS = [json.loads(line) for line in open(HERE / "tasks" / "pilot.jsonl", encoding="utf-8")]


def right_calls(task: dict) -> list[dict]:
    truth = task["ground_truth"]
    truth = json.loads(truth) if isinstance(truth, str) else truth
    if task["env"] == "workplace_assistant":
        return truth
    return [{"name": "return_constant", "arguments": json.dumps({"a": v})} for v in truth]


def fake_model() -> FastAPI:
    """`right` makes every needed call, `wrong` leaves out the last one, `down` always fails."""
    app, by_prompt = FastAPI(), {t["responses_create_params"]["input"][-1]["content"]: t for t in TASKS}

    @app.post("/r/{run}/{sample}/v1/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        if body["model"] == "down":
            return {"error": "no choices here"}
        prompt = next(m["content"] for m in body["messages"] if m["role"] == "user")
        prompt = prompt if isinstance(prompt, str) else prompt[0]["text"]
        calls = right_calls(by_prompt[prompt])
        calls = calls[:-1] if body["model"] == "wrong" else calls
        done = sum(m["role"] == "tool" for m in body["messages"])
        message = {"role": "assistant", "content": "All done."}
        if done < len(calls):
            message = {"role": "assistant", "content": None, "tool_calls": [
                {"id": f"call_{done}", "type": "function", "function": calls[done]}]}
        return {"id": "x", "object": "chat.completion", "created": 0, "model": body["model"],
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}

    @app.get("/last_error/{run}/{model}")
    async def last_error(run: str, model: str):
        return {"error": f"{model}: the key is wrong"}

    return app


@pytest.fixture(scope="module")
def gateway():
    server = uvicorn.Server(uvicorn.Config(fake_model(), host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        pass
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join()


def collect(gateway, out, *agents):
    return subprocess.run([sys.executable, str(HERE / "run.py"), "--set", "pilot", "--agents", *agents,
                           "--gateway", gateway, "--out", str(out)], capture_output=True, text=True, encoding="utf-8", timeout=110)


def test_verifiers_tell_right_from_wrong(gateway, tmp_path):
    done = collect(gateway, tmp_path, "right", "wrong")
    assert done.returncode == 0, done.stdout + done.stderr
    for env in ("workplace_assistant", "math_advanced_calculations"):
        ids = [t["id"] for t in TASKS if t["env"] == env]
        for agent, reward in (("right", 1.0), ("wrong", 0.0)):
            rows = [json.loads(x) for x in open(tmp_path / "pilot" / f"{env}__{agent}.jsonl", encoding="utf-8")]
            assert [r["id"] for r in rows] == ids and {r["reward"] for r in rows} == {reward}, (env, agent)
            assert all(r["final_state"] for r in rows)


def test_a_broken_model_is_reported_not_scored(gateway, tmp_path):
    done = collect(gateway, tmp_path, "down", "right")
    assert done.returncode == 1 and "7 did not finish. Problem: down: the key is wrong" in done.stdout
    assert not (tmp_path / "pilot" / "workplace_assistant__down.jsonl").exists()  # nothing half-done to share
    assert (tmp_path / "pilot" / "workplace_assistant__right.jsonl").read_text()


def test_a_missing_gateway_is_explained(tmp_path):
    done = collect("http://127.0.0.1:9", tmp_path, "right")
    assert done.returncode == 2 and "Start it first" in done.stdout


def calls(*pairs):
    return {"response": {"output": [{"type": "function_call", "name": n, "arguments": json.dumps(a)} for n, a in pairs]}}


def test_final_state_lists_only_what_changed():
    crm = "customer_relationship_manager_"
    text = final_state("workplace_assistant", calls(
        (crm + "search_customers", {"customer_name": "Casey"}),
        (crm + "delete_customer", {"customer_id": "00000014"}),
        (crm + "update_customer", {"customer_id": "00000001", "field": "status", "new_value": "Lost"}),
        ("analytics_create_plot", {"time_min": "2023-11-01", "time_max": "2023-11-02",
                                   "value_to_plot": "total_visits", "plot_type": "bar"})))
    lines = text.splitlines()
    assert len(lines) == 3 and "00000014" in lines[0] and lines[0].startswith("Deleted from customer records")
    assert lines[1].startswith("Changed in customer records") and lines[1].endswith('now has {"status": "Lost"}')
    assert lines[2].startswith("Added to plots") and "search" not in text


def test_final_state_when_nothing_changed():
    assert "Nothing changed" in final_state("workplace_assistant", calls(("email_search_emails", {"query": "x"})))


MAIN = {(t["env"], t["id"]): t for t in map(json.loads, open(HERE / "tasks" / "main.jsonl", encoding="utf-8"))}


def test_disputed_tasks_are_found_by_rule():
    found = {(env, i): disputed_task(t) for (env, i), t in MAIN.items()}
    by_kind = {k: sorted(i for (_, i), v in found.items() if v == k) for k in ("overdue", "powers")}
    assert by_kind == {"overdue": [44, 148, 218, 266, 492, 501], "powers": [1670, 3733]}


def test_same_charts_in_another_order_are_disputed_but_a_missing_one_is_not():
    task = MAIN["workplace_assistant", 442]
    done = [{"type": "function_call", **c} for c in right_calls(task)]
    failed = {"reward": 0.0, "response": {"output": done[::-1]}}
    assert disputed_run(task, failed) == "order" and disputed_run(task, {**failed, "reward": 1.0}) is None
    assert disputed_run(task, {"reward": 0.0, "response": {"output": done[:1]}}) is None


def test_rounding_is_disputed_but_a_wrong_value_is_not():
    task = MAIN["math_advanced_calculations", 3082]
    want = json.loads(task["ground_truth"])

    def run(values):
        return {"reward": 0.0, "response": {"output": [
            {"type": "function_call_output", "output": json.dumps({"solution": v})} for v in values]}}

    assert disputed_run(task, run([want[0] * (1 + 1e-14), want[1]])) == "rounding"
    assert disputed_run(task, run([want[0] * 1.001, want[1]])) is None
