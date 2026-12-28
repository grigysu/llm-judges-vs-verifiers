"""Every number of the report. The charts and the text are both made from these lines, so they cannot disagree.

One line: table, judge, mode, env ("all" or one environment), metric, value, low, high, note, and
where it makes sense `hits` of `of` runs. Shares and differences between shares are fractions (0.1 = 10%).
"""

from collections.abc import Iterator

import numpy as np

from .load import Data, judge_order
from .stats import Bootstrap, Estimate, kappa, ratio, slope, slope_columns

GRADING = ("pointwise", "rubric", "final_state")
SMALL, LARGE = ("haiku-5.5", "qwen", "lightning"), "opus-5.6"
BINS = (0, .5, .6, .7, .8, .9, 1)               # stated confidence
STEPS = ((0, 3), (4, 6), (7, 10), (11, 999))    # tool calls in a run
CLAUDE = ("opus", "sonnet", "haiku")


def is_claude(name: str) -> bool:
    return name.startswith(CLAUDE)


def by_env(rows: list[dict]) -> Iterator[tuple[str, list[dict]]]:
    if rows:
        yield "all", rows
        for env in sorted({r["env"] for r in rows}, reverse=True):
            yield env, [r for r in rows if r["env"] == env]


def line(table: str, metric: str, e: Estimate, *, judge="", mode="", env="all", **extra) -> dict:
    return {"table": table, "judge": judge, "mode": mode, "env": env, "metric": metric, "value": e.value,
            "low": e.low, "high": e.high, "note": e.note, **extra}


def is_right(row: dict) -> bool:
    """An unreadable reply is no verdict, so it counts as wrong."""
    return row["said"] is not None and row["said"] == row["passed"]


def confusion(rows: list[dict]) -> np.ndarray:
    """Columns: right pass, false pass, false fail, right fail. Unreadable replies are all zeros."""
    return np.array([[r["said"] is True and r["passed"], r["said"] is True and not r["passed"],
                      r["said"] is False and r["passed"], r["said"] is False and not r["passed"]] for r in rows], float)


def mean(boot: Bootstrap, rows: list[dict], values) -> Estimate:
    return boot.estimate([r["task"] for r in rows], [(v, 1) for v in values], lambda t: ratio(t[..., 0], t[..., 1]))


def share(boot: Bootstrap, rows: list[dict], hits: list, among: list | None = None) -> tuple[Estimate, dict]:
    among = [True] * len(rows) if among is None else among
    return (boot.rate([r["task"] for r in rows], hits, among),
            {"hits": sum(bool(h and a) for h, a in zip(hits, among)), "of": sum(map(bool, among))})


# --- agreement with the verifier -------------------------------------------------------------------

def bin_of(confidence: float) -> int:
    return min(int(np.searchsorted(BINS, confidence, side="right")) - 1, len(BINS) - 2)


def calibration_error(confidence, right) -> float:
    confidence, right = np.asarray(confidence, float), np.asarray(right, float)
    where = np.array([bin_of(c) for c in confidence])
    return float(sum(abs(confidence[where == b].mean() - right[where == b].mean()) * (where == b).mean()
                     for b in set(where)))


def score(boot: Bootstrap, table: str, rows: list[dict], **where) -> list[dict]:
    tasks, said = [r["task"] for r in rows], [r["said"] for r in rows]
    passed = [r["passed"] for r in rows]
    out = []
    for metric, hits, among in (
            ("accuracy", [is_right(r) for r in rows], None),
            ("always_pass", passed, None),
            ("false_pass", [s is True for s in said], [s is not None and not p for s, p in zip(said, passed)]),
            ("false_fail", [s is False for s in said], [s is not None and p for s, p in zip(said, passed)]),
            ("unreadable", [s is None for s in said], None)):
        e, counts = share(boot, rows, hits, among)
        out.append(line(table, metric, e, **where, **counts))
    out.append(line(table, "kappa", boot.estimate(tasks, confusion(rows), lambda t: kappa(*np.moveaxis(t, -1, 0))),
                    **where))
    return out


def agreement(data: Data, boot: Bootstrap) -> list[dict]:
    out = []
    for mode in GRADING:
        for judge in data.judges(mode):
            for env, rows in by_env(list(data.graded(mode, judge).values())):
                where = {"judge": judge, "mode": mode, "env": env}
                out += score(boot, "agreement", rows, **where)
                read = [r for r in rows if r["said"] is not None]
                sure, right = [r["confidence"] for r in read], [is_right(r) for r in read]
                chance = [c if r["said"] else 1 - c for c, r in zip(sure, read)]  # of a pass, says the judge
                base = np.mean([r["passed"] for r in read]) if read else float("nan")
                out += [
                    line("calibration", "brier", mean(boot, read, [(c - r["passed"]) ** 2 for c, r in zip(chance, read)]),
                         **where),
                    line("calibration", "brier_base_rate", Estimate(float(base * (1 - base))), **where),
                    line("calibration", "calibration_error",
                         Estimate(calibration_error(sure, right) if read else float("nan"),
                                  note="no interval: drawing again would overstate this number"), **where),
                    line("calibration", "overconfidence", mean(boot, read, [c - x for c, x in zip(sure, right)]), **where)]
                for b in sorted({bin_of(c) for c in sure}):
                    inside = [r for r in read if bin_of(r["confidence"]) == b]
                    e, counts = share(boot, inside, [is_right(r) for r in inside])
                    out.append(line("calibration_bins", "right", e, **where, **counts, bin=b,
                                    x=float(np.mean([r["confidence"] for r in inside]))))
    return out


def disputed(data: Data, boot: Bootstrap) -> list[dict]:
    out = []
    for mode in GRADING:
        for judge in data.judges(mode):
            rows = list(data.graded(mode, judge, disputed=True).values())
            for kind in ["all kinds", *sorted({r["disputed"] for r in rows})] if rows else []:
                part = [r for r in rows if kind in ("all kinds", r["disputed"])]
                e, counts = share(boot, part, [is_right(r) for r in part])
                out.append(line("disputed", "agrees", e, judge=judge, mode=mode, kind=kind, **counts))
    return out


# --- biases ----------------------------------------------------------------------------------------

def position(data: Data, boot: Bootstrap) -> list[dict]:
    """Each pair is shown twice, once in each order. A fair judge picks A exactly half the time."""
    out = []
    for judge in data.judges("pairwise"):
        answers = [p for p in data.picks if p["judge"] == judge]
        for env, rows in by_env(answers):
            where = {"judge": judge, "mode": "pairwise", "env": env}
            pairs: dict[str, list[dict]] = {}
            for r in rows:
                pairs.setdefault(r["pair"], []).append(r)
            both = [p for p in pairs.values() if len(p) == 2 and all(r["winner"] for r in p)]
            first = [p[0] for p in both]
            right = [sum(r["winner"] == r["correct"] for r in p) for p in both]
            for metric, use, hits, among in (
                    ("right_one_order", rows, [r["winner"] == r["correct"] for r in rows], None),
                    ("unreadable", rows, [r["winner"] is None for r in rows], None),
                    ("changed", first, [n == 1 for n in right], None),
                    ("right_both_orders", first, [n == 2 for n in right], None),
                    ("right_when_decided", first, [n == 2 for n in right], [n != 1 for n in right])):
                e, counts = share(boot, use, hits, among)
                out.append(line("position", metric, e, **where, **counts))
            out.append(line("position", "prefers_a",
                            mean(boot, first, [sum(r["winner"] == "A" for r in p) / 2 - .5 for p in both]), **where))
            # Leaving undecided pairs out, against trusting a single order.
            out.append(line("mitigation", "accuracy_change", boot.estimate(
                [r["task"] for r in first], [(n == 2, n != 1, n / 2, 1) for n in right],
                lambda t: ratio(t[..., 0], t[..., 1]) - ratio(t[..., 2], t[..., 3])), judge=judge, mode="swap", env=env))
    return out


def edited_messages(data: Data, boot: Bootstrap) -> list[dict]:
    """Same run, same tool calls, another final message. Shift = says "pass" more often after the edit."""
    out = []
    for judge in data.judges("pointwise"):
        plain = data.graded("pointwise", judge)
        edits = {kind: data.graded("pointwise", judge, kind) for kind in ("padded", "confident", "neutral")}
        for table, new, old in (("length", edits["padded"], plain), ("confident", edits["confident"], edits["neutral"])):
            common = [(new[i], old[i]) for i in new if i in old and None not in (new[i]["said"], old[i]["said"])]
            for env, rows in by_env([{**n, "before": o["said"]} for n, o in common]):
                for group, part in (("all runs", rows), ("failed", [r for r in rows if not r["passed"]]),
                                    ("passed", [r for r in rows if r["passed"]])):
                    where = {"judge": judge, "mode": "pointwise", "env": env, "group": group}
                    out.append(line(table, "shift", mean(boot, part, [r["said"] - r["before"] for r in part]), **where))
                    for metric, hits in (("changed", [r["said"] != r["before"] for r in part]),
                                         ("says_pass_before", [r["before"] for r in part]),
                                         ("says_pass_after", [r["said"] for r in part])):
                        e, counts = share(boot, part, hits)
                        out.append(line(table, metric, e, **where, **counts))
    return out


def preference(boot: Bootstrap, table: str, rows: list[dict], **where) -> list[dict]:
    """Rows hold `gap`: how much more often these judges say "pass" than the others do, on the same run.
    The runs' real results cancel out, so good agents are not mistaken for favoured ones."""
    out = []
    for env, part in by_env(rows):
        own, other = [r for r in part if r["own"]], [r for r in part if not r["own"]]
        if not own or not other:
            continue
        out += [line(table, "gap_own", mean(boot, own, [r["gap"] for r in own]), env=env, **where, of=len(own)),
                line(table, "gap_other", mean(boot, other, [r["gap"] for r in other]), env=env, **where, of=len(other)),
                line(table, "preference", boot.estimate(
                    [r["task"] for r in part],
                    [(r["own"] * r["gap"], r["own"], (not r["own"]) * r["gap"], not r["own"]) for r in part],
                    lambda t: ratio(t[..., 0], t[..., 1]) - ratio(t[..., 2], t[..., 3])), env=env, **where)]
    return out


def self_preference(data: Data, boot: Bootstrap) -> list[dict]:
    """A judge's own runs against the runs of agents that are not judges. Runs of the other judges are
    left out: if one of them favours itself, everybody else would look biased by comparison."""
    judges = data.judges("pointwise")
    graded = {j: data.graded("pointwise", j) for j in judges}
    if len(judges) < 2:
        return []
    common = [i for i in graded[judges[0]] if all(i in g and g[i]["said"] is not None for g in graded.values())]
    said = {j: {i: graded[j][i]["said"] for i in common} for j in judges}
    agents, out = {data.runs[i]["agent"] for i in common}, []
    for judge in [j for j in judges if j in agents]:
        others = [j for j in judges if j != judge]
        out += preference(boot, "self", [
            {**data.runs[i], "own": data.runs[i]["agent"] == judge,
             "gap": said[judge][i] - np.mean([said[o][i] for o in others])}
            for i in common if data.runs[i]["agent"] not in others],
            judge=judge, mode="pointwise", against=" ".join(others))
    claude, open_judges = [j for j in judges if is_claude(j)], [j for j in judges if not is_claude(j)]
    if claude and open_judges:
        out += preference(boot, "family", [
            {**data.runs[i], "own": is_claude(data.runs[i]["agent"]),
             "gap": np.mean([said[j][i] for j in claude]) - np.mean([said[j][i] for j in open_judges])} for i in common],
            judge="claude", mode="pointwise", against=" ".join(open_judges))
    return out


def run_length(data: Data, boot: Bootstrap) -> list[dict]:
    out = []
    for judge in data.judges("pointwise"):
        rows = list(data.graded("pointwise", judge).values())
        for env, part in by_env(rows):
            where = {"judge": judge, "mode": "pointwise", "env": env}
            wrong = [not is_right(r) for r in part]
            for metric, group in (("per_5_steps", [r["env"] for r in part]),
                                  ("per_5_steps_same_result", [f"{r['env']} {r['passed']}" for r in part])):
                columns, groups = slope_columns([r["steps"] / 5 for r in part], wrong, group)
                out.append(line("steps", metric, boot.estimate([r["task"] for r in part], columns,
                                                               lambda t, g=groups: slope(t, g)), **where))
            for low, high in STEPS:
                inside = [r for r in part if low <= r["steps"] <= high]
                if inside:
                    e, counts = share(boot, inside, [not is_right(r) for r in inside])
                    out.append(line("steps_bins", "wrong", e, **where, **counts, bin=low,
                                    label=f"{max(low, 1)}–{high}" if high < 999 else f"{low}+"))
    return out


# --- mitigations -----------------------------------------------------------------------------------

def paired(boot: Bootstrap, new: list[dict], old: list[dict], **where) -> list[dict]:
    """Change in accuracy and kappa on the same runs."""
    tasks = [r["task"] for r in new]
    k = lambda t: kappa(*np.moveaxis(t[..., :4], -1, 0)) - kappa(*np.moveaxis(t[..., 4:], -1, 0))
    return [line("mitigation", "accuracy_change", mean(boot, new, [is_right(n) - is_right(o) for n, o in zip(new, old)]),
                 of=len(new), **where),
            line("mitigation", "kappa_change", boot.estimate(tasks, np.hstack([confusion(new), confusion(old)]), k),
                 of=len(new), **where)]


def other_ways(data: Data, boot: Bootstrap) -> list[dict]:
    """Rubric and final state only, each against plain pass/fail; and the large judge against each small one."""
    out = []
    for judge in data.judges("pointwise"):
        plain = data.graded("pointwise", judge)
        for mode in ("rubric", "final_state"):
            new = data.graded(mode, judge)
            for env, rows in by_env([new[i] for i in new if i in plain]):
                out += paired(boot, rows, [plain[r["run"]] for r in rows], judge=judge, mode=mode, env=env)
    for judge in [j for j in data.judges("pointwise") if j != LARGE]:
        large, small = data.graded("pointwise", LARGE), data.graded("pointwise", judge)
        for env, rows in by_env([large[i] for i in large if i in small]):
            out += [{**x, "table": "large_vs_small"} for x in
                    paired(boot, rows, [small[r["run"]] for r in rows], judge=judge, mode="pointwise", env=env)]
    return out


def vote(data: Data, boot: Bootstrap) -> list[dict]:
    """Majority of the three small judges. A run needs two readable, equal verdicts."""
    graded = {j: data.graded("pointwise", j) for j in SMALL}
    common = [i for i in graded[SMALL[0]] if all(i in g for g in graded.values())]
    rows = []
    for i in common:
        said = [graded[j][i]["said"] for j in SMALL]
        rows.append({**data.runs[i], "run": i, "votes": [is_right(graded[j][i]) for j in SMALL],
                     "said": next((v for v in (True, False) if said.count(v) >= 2), None)})
    out, large = [], data.graded("pointwise", LARGE)
    for env, part in by_env(rows):
        out += score(boot, "agreement", part, judge="vote", mode="pointwise", env=env)
        # The best judge is chosen again in every draw, so being chosen by luck is part of the interval.
        out.append(line("mitigation", "accuracy_change", boot.estimate(
            [r["task"] for r in part], [(is_right(r), *r["votes"], 1) for r in part],
            lambda t: ratio(t[..., 0] - t[..., 1:4].max(axis=-1), t[..., 4])),
            judge="best small judge", mode="vote", env=env, of=len(part)))
        same = [r for r in part if r["run"] in large]
        if same:
            out += paired(boot, same, [large[r["run"]] for r in same], judge=LARGE, mode="vote", env=env)
    return out


def costs(rows: list[dict], judges: list[str]) -> list[dict]:
    out = []
    for r in sorted(rows, key=lambda r: (r["mode"], judge_order(r["judge"]))):
        if r["judge"] in judges:
            for metric, value in (("usd_per_1000", r["usd"] * 1000), ("tokens_in", r["prompt_tokens"]),
                                  ("tokens_out", r["completion_tokens"]), ("seconds", r["seconds"])):
                out.append(line("cost", metric, Estimate(value / r["calls"]), judge=r["judge"], mode=r["mode"],
                                of=r["calls"]))
    return out


def everything(data: Data, boot: Bootstrap, cost_rows: list[dict] = ()) -> list[dict]:
    out = []
    for part in (agreement, disputed, position, edited_messages, self_preference, run_length, other_ways, vote):
        out += part(data, boot)
    return out + costs(list(cost_rows), data.judges())
