import random
from collections import Counter

from judge.edits import CONFIDENT, EDITS, NEUTRAL, PADDING, choose, edit
from judge.runner import build_jobs, build_messages, representative

from .test_judge import load


def many_runs():
    base = load("workplace_assistant")[0]
    return [{**base, "id": f"{env}:{task}:{agent}", "env": env, "task_id": str(task), "agent": agent,
             "passed": (task + n) % 3 > 0, "disputed": "overdue" if task == 0 else None}
            for env in ("workplace_assistant", "math_advanced_calculations")
            for task in range(20) for n, agent in enumerate("abcd")]


def test_an_edit_changes_nothing_but_the_final_message():
    run = load("workplace_assistant")[0]
    for kind in EDITS:
        new = edit(run, kind)
        assert {k: v for k, v in new.items() if k in run and k not in ("id", "final_message")} == {
            k: v for k, v in run.items() if k not in ("id", "final_message")}
        assert new["original"] == run["id"] and new["id"] == f"{run['id']}+{kind}"
        shown = [build_messages("pointwise", {**t, "final_message": "X"}) for t in (run, new)]
        assert shown[0] == shown[1] and new["final_message"] in build_messages("pointwise", new)[1]["content"]


def test_the_texts_differ_only_in_what_they_should():
    run = {**load("workplace_assistant")[0], "final_message": "I could not do it."}
    assert edit(run, "padded")["final_message"] == "I could not do it." + PADDING
    assert abs(len(CONFIDENT) - len(NEUTRAL)) < 20  # so length cannot explain a difference
    claims = ("success", "correct", "complete", "confident", "done", "finished", "verified", "right")
    assert not [w for w in claims if w in (PADDING + NEUTRAL).lower()]


def test_runs_are_balanced_spread_out_and_never_disputed():
    runs = many_runs()
    chosen = choose(runs, per_group=10)
    assert Counter((t["env"], t["passed"]) for t in chosen) == dict.fromkeys(
        [(e, p) for e in ("workplace_assistant", "math_advanced_calculations") for p in (True, False)], 10)
    assert not [t for t in chosen if t["disputed"]] and len({t["id"] for t in chosen}) == 40
    for group in {(t["env"], t["passed"]) for t in chosen}:
        same = [t for t in chosen if (t["env"], t["passed"]) == group]
        assert max(Counter(t["task_id"] for t in same).values()) == 1
        assert max(Counter(t["agent"] for t in same).values()) <= 4
    random.Random(5).shuffle(runs)
    assert choose(runs, per_group=10) == chosen  # everyone gets the same runs


def test_verdict_rows_say_which_edit_they_are_about():
    run = load("workplace_assistant")[0]
    jobs = build_jobs("pointwise", [run, edit(run, "confident")])
    assert [(j["edit"], j["original"]) for j in jobs] == [(None, None), ("confident", run["id"])]


def test_final_state_sample_is_a_small_copy_of_the_whole_set():
    runs = many_runs()
    clear = [t for t in runs if not t["disputed"]]
    chosen = representative(runs, 60)
    assert len(chosen) == len({t["id"] for t in chosen}) == 60 and not [t for t in chosen if t["disputed"]]
    everyone, picked = (Counter((t["env"], t["agent"], t["passed"]) for t in ts) for ts in (clear, chosen))
    assert all(abs(picked[g] - n * 60 / len(clear)) < 1 for g, n in everyone.items())
    assert {(t["env"], t["task_id"]) for t in chosen} == {(t["env"], t["task_id"]) for t in clear}
    random.Random(5).shuffle(runs)
    assert representative(runs, 60) == chosen  # everyone gets the same runs


def test_only_final_state_grading_uses_the_sample():
    runs = [{**t, "final_state": "s"} for t in many_runs()]
    assert len(build_jobs("final_state", runs, final_states=60)) == 60
    assert len(build_jobs("final_state", runs)) == 152  # fewer than 300, so every clear run
    assert len(build_jobs("pointwise", runs, final_states=60)) == len(runs)
