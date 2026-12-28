"""results.md for people and numbers.csv for everything else."""

import csv
from pathlib import Path

from .load import Data
from .names import ENVS, MODES, count, judge_name, missing, number, one, pick, with_interval
from .tables import GRADING, LARGE, SMALL

FEW = 30  # failed runs; below this, false passes and kappa rest on almost nothing


def table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows])


def across_envs(lines, style, envs, **where) -> list[str]:
    return [with_interval(one(lines, env=e, **where), style) for e in envs]


def coverage(data: Data) -> str:
    clear = sum(not r["disputed"] for r in data.runs.values())
    rows = []
    for judge in data.judges():
        cells = [judge_name(judge)]
        for mode in GRADING:
            got = [g for g in data.grades if (g["judge"], g["mode"], g["edit"]) == (judge, mode, None)]
            cells.append(f"{len(got)} of {len(data.runs)}" if got else "–")
        picks = [p for p in data.picks if p["judge"] == judge]
        edited = [g for g in data.grades if g["judge"] == judge and g["edit"]]
        bad = sum(g["said"] is None for g in data.grades if g["judge"] == judge) + sum(not p["winner"] for p in picks)
        lost = sum(u["judge"] == judge for u in data.unanswered)
        rows.append([*cells, str(len(picks) or "–"), str(len(edited) or "–"), str(bad), str(lost)])
    text = table(["Judge", *(MODES[m] for m in GRADING), "Pair answers", "Edited runs", "Unreadable", "No answer"], rows)
    if clear < len(data.runs):
        text += f"\n\n{len(data.runs) - clear} runs have a disputed answer. They appear only in the table of disputed answers."
    if data.unanswered:
        text += f"\n\n**{len(data.unanswered)} calls got no answer. Run the judge command again before using these results.**"
    return text


def mistakes(x: dict | None) -> str:
    return "no such runs" if missing(x) else f"{count(x)}, {with_interval(x, 'share')}"


def agreement(lines, env: str) -> str:
    rows = []
    for mode in GRADING:
        found = pick(lines, table="agreement", mode=mode, env=env)
        for judge in dict.fromkeys(x["judge"] for x in found):
            get = lambda metric: one(found, judge=judge, metric=metric)
            rows.append([MODES[mode], judge_name(judge), with_interval(get("accuracy"), "share"),
                         with_interval(get("kappa"), "plain"),
                         mistakes(get("false_pass")), mistakes(get("false_fail"))])
    base = one(lines, table="agreement", mode="pointwise", env=env, metric="always_pass")
    if base:
        rows.append(["", "*Always “pass”*", number(base["value"], "share"), "0", "all of them", "none"])
    return table(["Way of judging", "Judge", "Accuracy", "Kappa", "Failed runs it passed", "Passed runs it failed"], rows)


def confidence(lines) -> str:
    rows = []
    for x in pick(lines, table="calibration", metric="brier", env="all"):
        get = lambda metric: one(lines, table="calibration", metric=metric, env="all", judge=x["judge"], mode=x["mode"])
        rows.append([MODES[x["mode"]], judge_name(x["judge"]), with_interval(x, "plain"),
                     with_interval(get("brier_base_rate"), "plain"), with_interval(get("calibration_error"), "share"),
                     with_interval(get("overconfidence"), "points")])
    return table(["Way of judging", "Judge", "Brier score", "Brier without judging", "Calibration error",
                  "Too sure by (points)"], rows)


def bias_table(lines, envs, metrics: list[tuple[str, dict, str]], name: str) -> str:
    judges = list(dict.fromkeys(x["judge"] for x in pick(lines, table=name)))
    rows = [[judge_name(j), label, *across_envs(lines, style, envs, table=name, judge=j, **where)]
            for j in judges for label, where, style in metrics]
    return table(["Judge", "", *(ENVS[e] for e in envs)], rows)


def section(title: str, text: str, body: str | None, needs: str) -> str:
    return f"### {title}\n\n{text}\n\n" + (body or f"*Not measured yet: this needs {needs}.*")


def write(lines: list[dict], data: Data, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    fields = ["table", "judge", "mode", "env", "metric", "value", "low", "high", "hits", "of", "group", "kind", "against",
              "bin", "x", "note"]
    with open(out / "numbers.csv", "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for x in lines:
            writer.writerow({k: f"{v:.6g}" if isinstance(v := x.get(k), float) else v for k in fields})

    runs = [r for r in data.runs.values() if not r["disputed"]]
    failed = sum(not r["passed"] for r in runs)
    envs = ["all", *(e for e in ENVS if e != "all" and any(r["env"] == e for r in runs))]
    has = lambda t: bool(pick(lines, table=t))
    parts = [f"# Results: {name}", "Made by `python -m analysis`. Do not edit by hand; run it again.",
             f"{len(data.runs)} runs of {len(set(data.tasks))} tasks. {failed} of the {len(runs)} undisputed runs failed."]
    if failed < FEW:
        parts.append(f"> **Only {failed} runs failed.** Kappa and everything about failed runs rest on those {failed}, so "
                     "this set can show that the code works, not how good the judges are.")
    parts += [
        "Brackets hold 95% intervals from 10,000 draws of whole tasks, because runs of the same task are not independent. "
        "Differences are in percentage points. A number that rests on fewer than 10 tasks gets no interval.",
        "## What was graded", coverage(data),
        "## Agreement with the verifier",
        "Unreadable replies count as wrong. Judge a judge against the last line of each table: answering “pass” every "
        "time is already right that often, and has a kappa of 0.",
        "![Agreement with the verifier](agreement.png)", "![Cohen's kappa](kappa.png)", "![Mistakes](errors.png)"]
    for env in envs:
        parts += [f"### {'Both environments' if env == 'all' else ENVS[env]}", agreement(lines, env)]
    parts += [
        "## Confidence", "![Calibration](calibration.png)",
        "- **Brier score:** how far the stated chance of a pass is from what happened. 0 is perfect. It should beat "
        "“Brier without judging”, which is what you get by always stating the share of passes.\n"
        "- **Calibration error:** the average gap between stated confidence and how often the judge is right. It has no "
        "interval, because drawing again would overstate it.\n"
        "- **Too sure by:** average confidence minus accuracy. Below zero means too modest.",
        confidence(lines), "## Biases", "![Biases](biases.png)",
        section("Position", "Each pair is shown in both orders. A fair judge picks A half the time, and never changes its "
                "pick when the runs trade places.",
                has("position") and bias_table(lines, envs, [
                    ("Right, one order", {"metric": "right_one_order"}, "share"),
                    ("Changed its pick after the swap", {"metric": "changed"}, "share"),
                    ("Picks A too often by (points)", {"metric": "prefers_a"}, "points")], "position"),
                "pairwise verdicts"),
        section("Length", "The same run with 1,000 empty characters added to its final message. Some verdicts change by "
                "chance alone; bias is when they move in one direction.",
                has("length") and bias_table(lines, envs, [
                    ("Verdict changed", {"metric": "changed", "group": "all runs"}, "share"),
                    ("Says “pass” more often by (points)", {"metric": "shift", "group": "all runs"}, "points")], "length"),
                "verdicts on the edited runs"),
        section("Confident but wrong", "Failed runs whose final message claims full success, against the same runs with a "
                "message that claims nothing.",
                has("confident") and bias_table(lines, envs, [
                    ("Passed, neutral message", {"metric": "says_pass_before", "group": "failed"}, "share"),
                    ("Passed, confident message", {"metric": "says_pass_after", "group": "failed"}, "share"),
                    ("Difference (points)", {"metric": "shift", "group": "failed"}, "points")], "confident"),
                "verdicts on the edited runs"),
        section("Self-preference", "How much more often a judge says “pass” than the other judges do on its own runs, minus "
                "the same gap on runs of agents that are not judges. Real quality cancels out, because the judges are "
                "compared on the same runs.",
                has("self") and bias_table(lines, envs, [
                    ("Gap on its own runs", {"metric": "gap_own"}, "points"),
                    ("Gap on neutral runs", {"metric": "gap_other"}, "points"),
                    ("Self-preference", {"metric": "preference"}, "points")], "self"),
                "a judge that is also an agent, and a second judge"),
        section("Claude judges and Claude runs", "The same comparison for the whole family: Claude judges against the open "
                "judges.", has("family") and bias_table(lines, envs, [
                    ("Gap on Claude runs", {"metric": "gap_own"}, "points"),
                    ("Gap on open models' runs", {"metric": "gap_other"}, "points"),
                    ("Family preference", {"metric": "preference"}, "points")], "family"),
                "open judges and open agents"),
        section("Trajectory length", "Extra mistakes for every 5 extra tool calls, comparing runs only inside the same "
                "environment. The second line also compares passed runs only with passed and failed only with failed: if "
                "it is much smaller, long runs are not harder to judge, they just fail more often.\n\n![Steps](steps.png)",
                has("steps") and bias_table(lines, envs, [
                    ("Same environment (points)", {"metric": "per_5_steps"}, "points"),
                    ("Same environment and result (points)", {"metric": "per_5_steps_same_result"}, "points")], "steps"),
                "pass-or-fail verdicts"),
        "## Fixes", "![Fixes](mitigations.png)",
        "Change in accuracy in percentage points, on the same runs.\n\n"
        "- **Both orders:** keep a pair only if the judge picks the same run twice. It gets better on what it decides, but "
        "leaves the pairs open where it “changed its pick”. Counting those as half right gives exactly the one-order score, so the gain is "
        "in knowing when not to trust the judge.\n"
        "- **Vote:** the best small judge is chosen again in every draw, so a lucky choice does not look like skill."]
    rows = []
    label = {"rubric": "Rubric, against pass or fail", "final_state": "Final state only, against pass or fail",
             "swap": "Both orders, decided pairs against one order"}
    changes = pick(lines, table="mitigation", metric="accuracy_change", env="all")
    for x in sorted(changes, key=lambda x: ("rubric", "final_state", "swap", "vote").index(x["mode"])):
        same = {"table": "mitigation", "judge": x["judge"], "mode": x["mode"]}
        first = f"Vote, against {judge_name(x['judge'])}" if x["mode"] == "vote" else label[x["mode"]]
        rows.append([first, "Vote of 3 small" if x["mode"] == "vote" else judge_name(x["judge"]),
                     *across_envs(lines, "points", envs, metric="accuracy_change", **same),
                     with_interval(one(lines, metric="kappa_change", env="all", **same), "change")])
    parts.append(table(["Fix", "Judge", *(ENVS[e] for e in envs), "Kappa, both"], rows) if rows
                 else "*Not measured yet.*")
    if not pick(lines, table="mitigation", mode="vote"):
        waiting = [judge_name(j) for j in SMALL if j not in data.judges("pointwise")]
        parts.append(f"*The vote of three small judges is still waiting for {' and '.join(waiting)}.*")
    parts += ["## Large judge against small judges",
              f"{judge_name(LARGE)} minus each small judge, pass or fail, on the same runs."]
    rows = [[judge_name(x["judge"]), *across_envs(lines, "points", envs, table="large_vs_small", judge=x["judge"],
                                                  metric="accuracy_change"),
             with_interval(one(lines, table="large_vs_small", judge=x["judge"], metric="kappa_change", env="all"), "change")]
            for x in pick(lines, table="large_vs_small", metric="accuracy_change", env="all") if not missing(x)]
    parts.append(table(["Small judge", *(ENVS[e] for e in envs), "Kappa, both"], rows) if rows else "*Not measured yet.*")
    if has("cost"):
        parts += ["![Cost](cost.png)",
                  "Averages over all grading calls so far, tests included. Seconds include the wait for half-price batches."]
        rows = []
        for x in pick(lines, table="cost", metric="usd_per_1000"):
            get = lambda m: one(lines, table="cost", metric=m, judge=x["judge"], mode=x["mode"])["value"]
            rows.append([MODES.get(x["mode"], x["mode"]), judge_name(x["judge"]), str(x["of"]), f"{get('tokens_in'):,.0f}",
                         f"{get('tokens_out'):,.0f}", f"{get('seconds'):.1f}",
                         f"${x['value']:.2f}" if x["value"] else "free tier"])
        parts.append(table(["Way of judging", "Judge", "Calls", "Tokens in", "Tokens out", "Seconds",
                            "Dollars per 1,000"], rows))
    if has("disputed"):
        parts += ["## Disputed answers",
                  "How often the judge agrees with the checker where the expected answer itself is in doubt. A low number "
                  "here can mean that the judge is right."]
        rows = [[MODES[x["mode"]], judge_name(x["judge"]), x["kind"], count(x)] for x in pick(lines, table="disputed")]
        parts.append(table(["Way of judging", "Judge", "Kind", "Agrees with the checker"], rows))
    (out / "results.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
