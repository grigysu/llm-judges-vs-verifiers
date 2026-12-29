"""The hand check: which runs people see, what stays hidden, and how their answers are counted."""

import csv
import json
from collections import Counter

import pytest

from audit import __main__ as audit

OFFICE, MATHS = audit.OFFICE, audit.MATHS


def run(env, task, agent, passed, disputed=None):
    return {"id": f"{env}:{task}:{agent}", "env": env, "agent": agent, "task_id": str(task), "passed": passed,
            "disputed": disputed, "task": f"Do {task}", "instructions": "", "tools": [], "final_message": "Done </script>",
            "final_state": "Nothing changed in any of the five databases.",
            "steps": [{"tool": "add", "arguments": '{"a": 1.0, "b": 2.0}', "output": '{"solution":4.2}'}]}


def many():
    return [run(env, task, agent, (task + n) % 3 > 0, "overdue" if task == 0 else None)
            for env in (OFFICE, MATHS) for task in range(30) for n, agent in enumerate(["opus-5", "haiku-5.5"])]


def answers(folder, who, given, sheet):
    (folder / "answers").mkdir(exist_ok=True)
    with open(folder / "answers" / f"hand-check-{who}.csv", "w", encoding="utf-8", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["run", "answer", "note", "sheet"])
        rows.writerows([n, a, "", sheet] for n, a in given.items())


def test_fifty_runs_half_of_them_failed_and_none_disputed():
    chosen = audit.pick(many())
    assert Counter((t["env"], t["passed"]) for t in chosen) == audit.SIZE
    assert len({t["id"] for t in chosen}) == 50 and not any(t["disputed"] for t in chosen)
    assert chosen == audit.pick(many()[::-1])  # the order of the files does not matter
    results = [t["passed"] for t in chosen]
    assert results != sorted(results) and results != sorted(results, reverse=True)


def test_the_sheet_does_not_give_the_result_or_the_agent_away(tmp_path):
    runs = {t["id"]: t for t in many()}
    audit.make_sheet(runs, tmp_path / "key.csv", tmp_path / "sheet.html")
    text = (tmp_path / "sheet.html").read_text(encoding="utf-8")
    data = json.loads(text.split('id="data">')[1].split("</script>")[0])
    assert len(data["runs"]) == 50
    assert set(data["runs"][0]) == {"env", "task", "note", "steps", "message", "state"}
    assert "haiku" not in text and "opus" not in text and '"passed"' not in text
    assert text.count("</script>") == 2  # the page's own two, not the one in the agents' messages


def test_a_second_sheet_keeps_the_same_runs_even_when_more_arrive(tmp_path):
    runs = {t["id"]: t for t in many()}
    audit.make_sheet(runs, tmp_path / "key.csv", tmp_path / "sheet.html")
    first = (tmp_path / "sheet.html").read_bytes()
    more = runs | {t["id"]: t for t in (run(OFFICE, 40 + n, "qwen", n % 2 == 0) for n in range(20))}
    audit.make_sheet(more, tmp_path / "key.csv", tmp_path / "sheet.html")
    assert (tmp_path / "sheet.html").read_bytes() == first


def test_a_changed_result_is_noticed(tmp_path):
    runs = {t["id"]: t for t in many()}
    audit.make_sheet(runs, tmp_path / "key.csv", tmp_path / "sheet.html")
    one = next(csv.DictReader(open(tmp_path / "key.csv", encoding="utf-8")))["id"]
    runs[one] = {**runs[one], "passed": not runs[one]["passed"]}
    with pytest.raises(SystemExit, match="its result changed"):
        audit.in_key(runs, tmp_path / "key.csv")


def test_votes_and_agreement():
    assert audit.vote([True, True, False]) is True
    assert audit.vote([True, False]) is None and audit.vote([True, False, None]) is None
    assert audit.vote([None, None, False]) is False
    a = audit.agree([(True, True), (True, True), (True, False), (False, False), (None, True)])
    assert (a["hits"], a["of"], a["unsure"]) == (3, 4, 1)
    assert a["passed"] == (2, 2) and a["failed"] == (1, 2)
    assert a["kappa"] == pytest.approx(0.5)


def test_the_report_lists_only_runs_where_people_and_checker_differ(tmp_path):
    runs = {t["id"]: t for t in many()}
    audit.make_sheet(runs, tmp_path / "key.csv", tmp_path / "sheet.html")
    chosen = audit.in_key(runs, tmp_path / "key.csv")
    sheet = audit.sheet_data(chosen)["sheet"]
    right = {n: "pass" if t["passed"] else "fail" for n, t in enumerate(chosen, 1)}
    flipped = right | {7: "fail" if right[7] == "pass" else "pass"}
    answers(tmp_path, "a", right, sheet)
    answers(tmp_path, "b", flipped, sheet)
    answers(tmp_path, "c", flipped | {9: "unsure", 10: ""}, sheet)
    people = audit.read_answers(tmp_path / "answers", sheet, len(chosen))
    assert {who: len(given) for who, given in people.items()} == {"a": 50, "b": 50, "c": 49}
    tasks = {(t["env"], t["task_id"]): {"ground_truth": "[4.2]"} for t in chosen}
    text = audit.report(chosen, people, tasks)
    assert "| a | 50 of 50 | 0 | 50 of 50" in text and "| c | 49 of 50 | 1 | 47 of 48" in text
    assert "| **Majority** | 50 of 50 | 0 | 49 of 50" in text
    assert "## Runs to discuss: 1\n" in text and "### Run 7:" in text and "the tools return 4.2" in text


def test_answers_from_another_sheet_are_refused(tmp_path):
    answers(tmp_path, "a", {1: "pass"}, "old")
    with pytest.raises(SystemExit, match="another version of the sheet"):
        audit.read_answers(tmp_path / "answers", "new", 50)
