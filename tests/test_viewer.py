"""The demo page: the right runs, the right scores, and safe text."""

import json
from pathlib import Path

import pytest

from viewer.__main__ import collect, moments
from viewer.page import HERE, page, shown

ROOT = Path(__file__).resolve().parent.parent
PILOT = (ROOT / "data/rollouts/pilot", [ROOT / "data/judgments/pilot"], ROOT / "data/disputed.csv")


def run(name, passed, *said, disputed=None, steps=1):
    return {"id": name, "task": f"Task {name}", "env": "workplace_assistant", "state": "Added to email: {}", "passed": passed,
            "disputed": disputed, "steps": [None] * steps,
            "verdicts": {"pointwise": {f"judge{n}": [s, 90, "why"] for n, s in enumerate(said)}} if said else {}}


def test_the_three_moments():
    runs = [run("long", False, False, False, steps=9), run("caught", False, False, False), run("split", False, True, False),
            run("missed", False, True, True), run("doubtful", False, True, True, disputed="overdue"), run("half graded", False, True)]
    assert moments(runs) == ["caught", "split", "doubtful"]
    assert moments([r for r in runs if r["id"] != "doubtful"]) == ["caught", "split", "missed"]
    assert moments([run("not graded", True)]) == []


def test_the_same_task_is_not_shown_twice():
    one, two = run("a", False, False, False), {**run("b", False, True, False), "task": "Task a"}
    assert moments([one, two, run("c", False, True, False, steps=5)]) == ["a", "c"]


def test_pilot_scores_match_the_analysis():
    data = collect(*PILOT)
    assert data["score"] == [["Opus 5.6", 39, 40], ["Haiku 5.5", 30, 40]]
    assert (len(data["runs"]), data["clear"], data["failed"], len(data["show"])) == (40, 40, 3, 3)


def test_disputed_runs_do_not_count(tmp_path):
    data = collect(*PILOT)
    wrong = next(r["id"] for r in data["runs"] if not r["verdicts"]["pointwise"]["opus-5.6"][0] == r["passed"])
    (tmp_path / "disputed.csv").write_text(f"id,kind,passed\n{wrong},powers,True\n", encoding="utf-8")
    assert collect(*PILOT[:2], tmp_path / "disputed.csv")["score"][0] == ["Opus 5.6", 39, 39]


def test_runs_for_the_talk_can_be_chosen():
    name = "workplace_assistant:510:haiku-5.5"
    assert collect(*PILOT, show=[name])["show"] == [name]
    with pytest.raises(SystemExit, match="no run nonsense"):
        collect(*PILOT, show=["nonsense"])


def test_text_from_a_run_cannot_become_code():
    text = page("A <b> title", 'About "it"', HERE / "demo.js", {"x": "</script><script>alert(1)</script>"})
    assert text.count("</script>") == 2 and "<title>A &lt;b&gt; title</title>" in text
    assert json.loads(text.split('id="data">')[1].split("</script>")[0]) == {"x": "</script><script>alert(1)</script>"}
    for code in ("run.js", "demo.js"):
        assert "innerHTML" not in (HERE / code).read_text(encoding="utf-8")


def test_long_tool_answers_are_cut_and_marked():
    long = {"env": "e", "task": "t", "instructions": "", "final_message": "m", "final_state": "s",
            "steps": [{"tool": "n", "arguments": "{}", "output": "x" * 50}, {"tool": "n", "arguments": "{}", "output": None}]}
    assert shown(long, 10)["steps"] == [["n", "{}", "x" * 10 + " … (cut here)"], ["n", "{}", None]]
    assert shown(long)["steps"][0][2] == "x" * 50
