import json
from pathlib import Path

import httpx
import pytest

from judge.parse import parse_reply
from judge.runner import build_jobs, build_messages, build_pairs, is_right, run_judge
from judge import runner
from judge.trajectories import load_gym, read_disputed, read_jsonl, write_jsonl

from .fake_provider import completion
from .helpers import Rig

FIXTURES = Path(__file__).parent / "fixtures"
ENVS = ("workplace_assistant", "math_advanced_calculations")


def load(env, agent="model-x"):
    return load_gym(FIXTURES / f"{env}.jsonl", env, agent)


@pytest.mark.parametrize("env", ENVS)
def test_real_gym_rollouts_load(env):
    runs = load(env)
    assert len(runs) == 5
    for run in runs:
        assert run["task"] and run["tools"] and run["final_message"]
        assert run["steps"] and all(s["output"] for s in run["steps"])
    assert [r["passed"] for r in runs] == ([False] + [True] * 4 if env == "workplace_assistant" else [True] * 5)


def test_prompt_hides_agent_label_and_reasoning(tmp_path):
    row = read_jsonl(FIXTURES / "workplace_assistant.jsonl")[0]
    row["response"]["output"].insert(0, {"type": "reasoning", "id": "r", "summary": [{"text": "SECRET THOUGHT"}]})
    write_jsonl(tmp_path / "r.jsonl", [row])
    run, = load_gym(tmp_path / "r.jsonl", "workplace_assistant", "model-x")
    for mode in ("pointwise", "rubric"):
        text = json.dumps(build_messages(mode, run))
        assert "model-x" not in text and "SECRET THOUGHT" not in text and "reward" not in text
        assert "analytics_create_plot" in text and "2023-11-30" in text


def test_dollar_signs_in_a_run_are_safe():
    run = {**load("workplace_assistant")[0], "task": "Pay $5 to $task {x}", "final_message": "$run"}
    assert "Pay $5 to $task {x}" in build_messages("pointwise", run)[1]["content"]


def test_final_state_needs_saved_state():
    run = load("workplace_assistant")[0]
    with pytest.raises(ValueError, match="final_state"):
        build_messages("final_state", run)
    text = build_messages("final_state", {**run, "final_state": "calendar: 1 event added"})[1]["content"]
    assert "1 event added" in text and "Step 1" not in text and run["final_message"] not in text


def test_duplicate_ids_are_refused(tmp_path):
    row = {**read_jsonl(FIXTURES / "workplace_assistant.jsonl")[0], "id": 7}
    write_jsonl(tmp_path / "r.jsonl", [row, row])
    with pytest.raises(ValueError, match="not unique"):
        load_gym(tmp_path / "r.jsonl", "workplace_assistant", "x")


def test_missing_task_id_is_refused(tmp_path):
    row = read_jsonl(FIXTURES / "workplace_assistant.jsonl")[0]
    del row["id"]
    write_jsonl(tmp_path / "r.jsonl", [row])
    with pytest.raises(ValueError, match="no task id"):
        load_gym(tmp_path / "r.jsonl", "workplace_assistant", "x")


def make_runs(outcomes: dict[str, str]):
    """outcomes: task -> one letter per agent, P or F."""
    base = load("workplace_assistant")[0]
    return [{**base, "id": f"e:{task}:m{i}", "task_id": task, "agent": f"m{i}", "passed": o == "P"}
            for task, row in outcomes.items() for i, o in enumerate(row)]


def test_pairs_are_one_pass_one_fail_and_spread_over_tasks():
    runs = make_runs({"t1": "PPFF", "t2": "PF", "t3": "PPPP", "t4": "FF"})
    pairs = build_pairs(runs, 3)
    assert all(g["passed"] and not b["passed"] and g["task_id"] == b["task_id"] for g, b in pairs)
    assert [p[0]["task_id"] for p in pairs[:2]].count("t1") == 1  # each task once before repeats
    assert pairs == build_pairs(list(reversed(runs)), 3)  # repeatable
    assert len(build_pairs(runs, 100)) == 5


def test_pairwise_jobs_cover_both_orders():
    first, second = build_jobs("pairwise", make_runs({"t": "PF"}))
    assert (first["correct"], second["correct"]) == ("A", "B")
    assert (first["agent_a"], second["agent_a"]) == ("m0", "m1")


@pytest.mark.parametrize("text, verdict", [
    ('{"verdict": "pass", "confidence": 90}', "pass"),
    ('Sure!\n```json\n{"reason": "x {y}", "verdict": "FAIL", "confidence": 10.5}\n```', "fail"),
    ('<think>{"verdict": "pass", "confidence": 1}</think>{"verdict": "fail", "confidence": 2}', "fail"),
    ('{"verdict": "pass", "confidence": 5} wait, no: {"verdict": "fail", "confidence": 60}', "fail"),
    ('{"verdict": "maybe", "confidence": 90}', None),
    ('{"verdict": "pass"}', None),
    ('{"verdict": "pass", "confidence": 900}', None),
    ('{"verdict": "pass", "confidence": true}', None),
    ("<think>never ends {", None),
    ("the run passed", None),
    ("", None),
    (None, None),
])
def test_parse_pointwise(text, verdict):
    parsed = parse_reply(text, "pointwise")
    assert (parsed and parsed["verdict"]) == verdict


def test_parse_other_modes():
    assert parse_reply('{"winner": "b", "confidence": 50}', "pairwise")["winner"] == "B"
    assert parse_reply('{"winner": "tie", "confidence": 50}', "pairwise") is None
    scores = {"target": 1, "complete": 0, "arguments": 1, "no_extra": 1, "grounded": 1}
    good = json.dumps({"criteria": scores, "verdict": "fail", "confidence": 50})
    assert parse_reply(good, "rubric")["criteria"] == scores
    assert parse_reply(good.replace('"complete": 0, ', ""), "rubric") is None


async def judge(rig, mode, runs):
    return await run_judge(rig.client, "http://gateway", "a", mode, build_jobs(mode, runs))


async def test_verdicts_are_scored_against_the_verifier():
    rows = await judge(Rig(), "pointwise", load("workplace_assistant"))
    assert all(r["valid"] for r in rows)
    assert [is_right(r) for r in rows] == [False, True, True, True, True]  # the fake judge passes everything


async def test_position_bias_shows_up_in_pairwise():
    rows = await judge(Rig(), "pairwise", make_runs({"t1": "PF", "t2": "FP"}))
    assert [is_right(r) for r in rows] == [True, False] * 2  # the fake judge always says A


async def test_unreadable_reply_is_asked_once_more_then_recorded():
    rig, runs = Rig(), load("workplace_assistant")[:1]
    nonsense = (200, completion("vendor/a", "I think it went well."), {})
    rig.fake.script["vendor/a"].append(nonsense)
    row, = await judge(rig, "pointwise", runs)
    assert row["valid"] and row["asked"] == 2 and len(row["raw"]) == 2

    rig = Rig()
    rig.fake.script["vendor/a"].extend([nonsense, nonsense])
    row, = await judge(rig, "pointwise", runs)
    assert not row["valid"] and row["asked"] == 2 and row["error"] is None and "verdict" not in row


@pytest.mark.parametrize("breaks, answered", [(2, True), (99, False)])
async def test_a_dropped_connection_is_tried_again(monkeypatch, breaks, answered):
    monkeypatch.setattr(runner, "RECONNECT", (0, 0, 0))
    tries = []

    def gateway(request):
        tries.append(request)
        if len(tries) <= breaks:
            raise httpx.ConnectError("connection reset")
        return httpx.Response(200, json=completion("a", '{"reason": "r", "verdict": "pass", "confidence": 90}'))

    async with httpx.AsyncClient(transport=httpx.MockTransport(gateway)) as client:
        row, = await run_judge(client, "http://gateway", "a", "pointwise", build_jobs("pointwise", load("workplace_assistant")[:1]))
    assert row["valid"] is answered and bool(row["error"]) is not answered
    assert len(tries) == (3 if answered else 4)


async def test_provider_failure_is_kept_apart_from_a_bad_reply():
    rig = Rig()
    rig.fake.script["vendor/a"].append((404, {"detail": "Function not found for account"}, {}))
    row, = await judge(rig, "pointwise", load("workplace_assistant")[:1])
    assert not row["valid"] and "Function not found" in row["error"]
    row, = await judge(rig, "pointwise", load("workplace_assistant")[:1])
    assert row["valid"]  # running again fills the gap


def test_shipped_instructions_are_the_locked_ones():
    assert runner.frozen_problem() is None


def test_any_change_to_what_judges_see_breaks_the_lock(monkeypatch):
    monkeypatch.setattr(runner, "FIX_REPLY", "Try again.")
    assert "not the locked ones" in runner.frozen_problem()
    monkeypatch.undo()
    monkeypatch.setattr(runner, "render_run", lambda t: "shown differently")
    assert "not the locked ones" in runner.frozen_problem()


def test_disputed_runs_are_graded_but_never_paired(tmp_path):
    (tmp_path / "d.csv").write_text("id,kind,passed\ne:1:a,overdue,False\n")
    disputed = read_disputed(tmp_path / "d.csv")
    assert disputed == {"e:1:a": "overdue"} and read_disputed(tmp_path / "none.csv") == {}
    runs = [{**t, "task_id": "same", "disputed": None} for t in load("workplace_assistant")]
    assert len(runner.build_pairs(runs, 100)) == 4  # one failed run against four that passed
    runs = [{**t, "disputed": None if t["passed"] else "overdue"} for t in runs]
    assert runner.build_pairs(runs, 100) == []
    assert [j["disputed"] for j in build_jobs("pointwise", runs)].count("overdue") == 1
