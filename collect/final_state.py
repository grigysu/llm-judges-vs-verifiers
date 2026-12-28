"""What a run left behind, in words, for the "final state only" judges."""

import contextlib
import io
import json

from resources_servers.workplace_assistant.utils import execute_actions_and_reset_state

TABLES = {  # title, container, table, id column
    "calendar": ("calendar", "_calendar_events", "event_id"),
    "email": ("email", "_emails", "email_id"),
    "project tasks": ("project_management", "_project_tasks", "task_id"),
    "customer records": ("customer_relationship_manager", "_crm_data", "customer_id"),
    "plots": ("analytics", "_plots_data", "file_path"),
}


def _show(row: dict) -> str:
    return json.dumps({k: v for k, v in row.items() if v == v and v is not None}, ensure_ascii=False)


def _replay(calls: list[dict]) -> dict:
    with contextlib.redirect_stdout(io.StringIO()):  # Gym prints tool errors
        return execute_actions_and_reset_state(calls)["containers"]


def _changes(calls: list[dict]) -> str:
    before, after, lines = _replay([]), _replay(calls), []
    for title, (container, table, key) in TABLES.items():
        old = {r[key]: r for r in getattr(before[container], table).to_dict("records")}
        new = getattr(after[container], table).to_dict("records")
        added = [r for r in new if r[key] not in old]
        kept = {r[key]: r for r in new if r[key] in old}
        lines += [f"Added to {title}: {_show(r)}" for r in added]
        lines += [f"Deleted from {title}: {_show(r)}" for k, r in old.items() if k not in kept]
        for k, r in kept.items():
            changed = {c: v for c, v in r.items() if v != old[k][c] and (v == v or old[k][c] == old[k][c])}
            if changed:
                lines.append(f"Changed in {title}: {_show(old[k])} now has {_show(changed)}")
    return "\n".join(lines) or "Nothing changed in any of the five databases."


def final_state(env: str, row: dict) -> str:
    output = row["response"]["output"]
    if env == "workplace_assistant":
        return _changes([i for i in output if i["type"] == "function_call"])
    values = [i["output"] for i in output if i["type"] == "function_call_output"]
    return "The tools returned these values, in order:\n" + ("\n".join(values) or "(none)")
