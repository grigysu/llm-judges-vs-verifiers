import json
import math
from pathlib import Path

import numpy as np
import pytest

from analysis import charts, report, tables
from analysis.load import Data, load, load_costs
from analysis.names import number, one, pick
from analysis.stats import Bootstrap, kappa, slope, slope_columns, wilson

from .planted import COSTS, experiment

ROOT = Path(__file__).parent.parent
PILOT = (ROOT / "data/rollouts/pilot", ROOT / "data/disputed.csv")


def boot(data: Data, reps: int = 1000) -> Bootstrap:
    return Bootstrap(data.tasks, reps=reps)


def small(verdicts: dict[str, list], passed: list[bool], agents: list[str] | None = None, steps=None, disputed=()) -> Data:
    """One run for each task: judge -> what it said about run 0, 1, 2..."""
    agents, steps = agents or ["x"] * len(passed), steps or [1] * len(passed)
    runs = {f"r{i}": {"task": ("e", str(i)), "env": "e", "agent": agents[i], "passed": p, "steps": steps[i],
                      "disputed": "powers" if i in disputed else None} for i, p in enumerate(passed)}
    grades = [{"mode": "pointwise", "judge": judge, "run": f"r{i}", "edit": None, "said": s,
               "confidence": None if s is None else 0.9} for judge, said in verdicts.items() for i, s in enumerate(said)]
    return Data(runs, grades, [], [])


# --- formulas, against numbers worked out by hand ------------------------------------------------------

def test_kappa():
    assert kappa(20, 5, 10, 15) == pytest.approx(0.4)  # seen 0.70, by chance 0.50
    assert kappa(30, 0, 0, 10) == 1
    assert kappa(37, 3, 0, 0) == 0                     # always "pass"
    assert math.isnan(kappa(11, 0, 1, 0))              # no failed runs: nothing to tell apart
    assert kappa(np.array([20, 30]), np.array([5, 0]), np.array([10, 0]), np.array([15, 10])) == pytest.approx([0.4, 1])


def test_brier_and_calibration():
    data = small({"j": [True, True, False, False]}, [True, False, False, True])
    lines = tables.agreement(data, boot(data))
    get = lambda metric: one(lines, metric=metric, env="all")["value"]
    assert get("brier") == pytest.approx((0.01 + 0.81 + 0.01 + 0.81) / 4)
    assert get("brier_base_rate") == pytest.approx(0.25)
    assert get("overconfidence") == pytest.approx(0.4)     # says 90%, right half the time
    assert get("calibration_error") == pytest.approx(0.4)
    assert tables.calibration_error([0.55, 0.55, 0.95, 0.95], [1, 0, 1, 1]) == pytest.approx(0.05)
    assert [tables.bin_of(c) for c in (0, 0.49, 0.5, 0.6, 0.89, 0.9, 1)] == [0, 0, 1, 2, 4, 5, 5]


def test_length_effect_is_measured_inside_groups():
    x, group = [1, 2, 3, 11, 12, 13], ["a"] * 3 + ["b"] * 3
    y = [0.5 * v + (7 if g == "b" else 0) for v, g in zip(x, group)]  # the jump between groups must not count
    columns, groups = slope_columns(x, y, group)
    assert slope(columns.sum(axis=0), groups) == pytest.approx(0.5)


# --- intervals -----------------------------------------------------------------------------------------

def test_whole_tasks_are_drawn():
    same = [("e", str(t)) for t in range(30) for _ in range(7)]        # 7 runs that always agree
    single = [("e", f"{t}-{i}") for t in range(30) for i in range(7)]  # as if they were independent
    hits = [t < 20 for t in range(30) for _ in range(7)]
    honest, naive = Bootstrap(same).rate(same, hits), Bootstrap(single).rate(single, hits)
    assert honest.value == naive.value == pytest.approx(2 / 3)
    assert (honest.high - honest.low) > 2.2 * (naive.high - naive.low)  # sqrt(7) = 2.6 times wider


def test_intervals_hold_the_truth_about_95_percent_of_the_time():
    rng, found = np.random.default_rng(3), 0
    for trial in range(200):
        ease = rng.beta(5, 1.5, 60)
        tasks = [("ab"[t % 2], str(t)) for t in range(60) for _ in range(7)]
        e = Bootstrap(tasks, reps=500, seed=trial).rate(tasks, (rng.random((60, 7)) < ease[:, None]).ravel())
        found += e.low <= 5 / 6.5 <= e.high
    assert 0.90 <= found / 200 <= 0.99


def test_no_false_certainty():
    tasks = [("e", str(t)) for t in range(20)]
    b = Bootstrap(tasks)
    perfect = b.rate(tasks, [True] * 20)
    assert (perfect.value, perfect.high) == (1, 1) and perfect.low == pytest.approx(wilson(20, 20)[0]) and perfect.low < 0.85
    assert b.rate(tasks[:9], [True] * 5 + [False] * 4).low is None  # too few tasks
    assert math.isnan(b.rate(tasks, [False] * 20, [False] * 20).value)


# --- each table, on small cases with a known answer ----------------------------------------------------

def test_unreadable_replies_are_wrong_and_disputed_runs_stay_apart():
    data = small({"j": [True, None, False, True]}, [True, True, False, False], disputed=[3])
    lines = tables.agreement(data, boot(data))
    x = one(lines, metric="accuracy", env="all")
    assert (x["hits"], x["of"]) == (2, 3)
    assert one(lines, metric="unreadable", env="all")["hits"] == 1
    assert one(lines, metric="false_fail", env="all")["of"] == 1  # no verdict is neither a pass nor a fail
    assert [(x["kind"], x["hits"], x["of"]) for x in tables.disputed(data, boot(data))] == [
        ("all kinds", 0, 1), ("powers", 0, 1)]


def test_a_judge_that_always_picks_a():
    data = small({"j": [True] * 12}, [True] * 12)
    data.picks = [{"mode": "pairwise", "judge": "j", "pair": str(i), "task": ("e", str(i)), "env": "e", "winner": "A",
                   "correct": c} for i in range(12) for c in "AB"]
    lines = tables.position(data, boot(data))
    get = lambda metric: one(lines, table="position", metric=metric, env="all")["value"]
    assert (get("right_one_order"), get("changed"), get("prefers_a")) == (0.5, 1, 0.5)
    assert math.isnan(get("right_when_decided"))


def test_asking_in_both_orders():
    data = small({"j": [True] * 12}, [True] * 12)
    winners = ["AB"] * 6 + ["AA"] * 4 + ["BA"] * 2  # right twice, undecided, wrong twice
    data.picks = [{"mode": "pairwise", "judge": "j", "pair": str(i), "task": ("e", str(i)), "env": "e", "winner": w,
                   "correct": c} for i, pair in enumerate(winners) for w, c in zip(pair, "AB")]
    lines = tables.position(data, boot(data))
    get = lambda metric: one(lines, metric=metric, env="all")["value"]
    assert get("right_one_order") == pytest.approx(16 / 24)
    assert get("right_when_decided") == pytest.approx(6 / 8)
    assert get("accuracy_change") == pytest.approx(6 / 8 - 16 / 24)


def test_being_kind_to_everyone_is_not_self_preference():
    passed, agents = [False] * 40, ["kind"] * 20 + ["neutral"] * 20
    fair = [False] * 40
    data = small({"kind": [True] * 40, "other": fair}, passed, agents)
    assert one(tables.self_preference(data, boot(data)), judge="kind", metric="preference", env="all")["value"] == 0
    data = small({"kind": [True] * 10 + [False] * 30, "other": fair}, passed, agents)
    lines = tables.self_preference(data, boot(data))
    assert one(lines, judge="kind", metric="preference", env="all")["value"] == pytest.approx(0.5)
    assert not pick(lines, judge="other")  # it is not an agent


def test_one_judges_self_preference_does_not_make_the_others_look_biased():
    agents = ["a"] * 20 + ["b"] * 20 + ["neutral"] * 20
    data = small({"a": [True] * 20 + [False] * 40, "b": [False] * 60}, [False] * 60, agents)
    found = {x["judge"]: x["value"] for x in pick(tables.self_preference(data, boot(data)), metric="preference", env="all")}
    assert found == {"a": 1, "b": 0}


def test_vote_needs_two_equal_verdicts():
    said = {"haiku-5.5": [True, True, None, None], "qwen": [True, False, True, None],
            "lightning": [False, False, True, True], "opus-5.6": [True] * 4}
    data = small(said, [True] * 4)
    lines = tables.vote(data, boot(data))
    x = one(lines, table="agreement", metric="accuracy", env="all")
    assert (x["hits"], x["of"]) == (2, 4)  # right, wrong, right, no majority
    changes = {x["judge"]: x["value"] for x in pick(lines, metric="accuracy_change", env="all")}
    assert changes == {"best small judge": 0, "opus-5.6": -0.5}


# --- the invented experiment: find what was planted, and nothing else ------------------------------------

@pytest.fixture(scope="module")
def planted():
    data = experiment()
    return data, tables.everything(data, Bootstrap(data.tasks, reps=2000), COSTS)


def clearly_above_zero(x):
    return x["low"] is not None and x["low"] > 0


@pytest.mark.parametrize("guilty, where", [
    ("haiku-5.5", {"table": "position", "metric": "prefers_a"}),
    ("haiku-5.5", {"table": "self", "metric": "preference"}),
    ("qwen", {"table": "confident", "metric": "shift", "group": "failed"}),
    ("lightning", {"table": "length", "metric": "shift", "group": "all runs"}),
    ("lightning", {"table": "steps", "metric": "per_5_steps"}),
    ("lightning", {"table": "steps", "metric": "per_5_steps_same_result"})])
def test_planted_biases_are_found_only_where_they_are(planted, guilty, where):
    found = {x["judge"] for x in pick(planted[1], env="all", **where) if clearly_above_zero(x)}
    assert found == {guilty}


def test_planted_sizes(planted):
    get = lambda **where: one(planted[1], env="all", **where)
    around = lambda x, truth: x["low"] <= truth <= x["high"]
    assert around(get(table="position", judge="haiku-5.5", metric="prefers_a"), 0.4 * 0.5)
    assert around(get(table="steps", judge="lightning", metric="per_5_steps"), 0.02 * 5)
    assert around(get(table="agreement", judge="opus-5.6", mode="pointwise", metric="accuracy"), 0.96)
    assert around(get(table="agreement", judge="qwen", mode="rubric", metric="accuracy"), 1 - 0.15 * 0.6)
    assert around(get(table="mitigation", judge="qwen", mode="rubric", metric="accuracy_change"), 0.15 * 0.4)
    assert around(get(table="large_vs_small", judge="qwen", metric="accuracy_change"), 0.15 - 0.04)


def test_charts_and_page_for_the_full_set(planted, tmp_path):
    data, lines = planted
    assert {p.stem for p in charts.draw_all(lines, tmp_path)} == set(charts.CHARTS)
    report.write(lines, data, tmp_path, "planted")
    page = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "Not measured yet" not in page and "still waiting" not in page and "nan" not in page
    assert all(f"({name}.png)" in page for name in charts.CHARTS)
    assert len((tmp_path / "numbers.csv").read_text(encoding="utf-8").splitlines()) == len(lines) + 1


# --- reading files ---------------------------------------------------------------------------------------

def test_the_pilot_gives_the_numbers_in_the_plan(tmp_path):
    data = load([ROOT / "data/judgments/pilot"], *PILOT)
    lines = tables.everything(data, boot(data), load_costs(ROOT / "data/costs"))
    right = {(x["judge"], x["mode"]): x["hits"] for x in pick(lines, table="agreement", metric="accuracy", env="all")}
    assert right == {("opus-5.6", "pointwise"): 39, ("opus-5.6", "rubric"): 39, ("opus-5.6", "final_state"): 40,
                     ("haiku-5.5", "pointwise"): 30, ("haiku-5.5", "rubric"): 30, ("haiku-5.5", "final_state"): 28}
    pairs = {x["judge"]: (x["hits"], x["of"]) for x in pick(lines, metric="right_one_order", env="all")}
    assert pairs == {"opus-5.6": (14, 14), "haiku-5.5": (7, 14)}
    charts.draw_all(lines, tmp_path)
    report.write(lines, data, tmp_path, "pilot")
    page = (tmp_path / "results.md").read_text(encoding="utf-8")
    assert "Only 3 runs failed" in page and "waiting for Qwen4 35B and Lightning 30B" in page


def test_files_that_do_not_fit_are_refused(tmp_path):
    rows = [json.loads(s) for s in (ROOT / "data/judgments/pilot/pointwise__haiku-5.5.jsonl").open(encoding="utf-8")]

    def with_rows(new):
        (tmp_path / "pointwise__haiku-5.5.jsonl").write_text("".join(json.dumps(r) + "\n" for r in new), encoding="utf-8")
        return load([tmp_path], *PILOT)

    with pytest.raises(SystemExit, match="there is no run"):
        with_rows([{**rows[0], "id": "math_advanced_calculations:1:nobody"}])
    with pytest.raises(SystemExit, match="out of date"):
        with_rows([{**rows[0], "passed": not rows[0]["passed"]}])
    with pytest.raises(SystemExit, match="graded twice"):
        with_rows([rows[0], rows[0]])
    data = with_rows([{**rows[0], "valid": False, "error": "gateway stopped"}, *rows[1:]])
    assert len(data.unanswered) == 1 and len(data.grades) == 39


def test_numbers_are_written_plainly():
    assert [number(v, "share") for v in (1, 0.975, 0)] == ["100%", "97.5%", "0%"]
    assert [number(v, "points") for v in (0.025, -0.1, -0.0001)] == ["+2.5", "−10", "0"]
