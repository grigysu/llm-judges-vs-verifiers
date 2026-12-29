"""Make one HTML file that holds its own code and data. It opens with a double click: no server, no internet."""

import html
import json
from pathlib import Path

HERE = Path(__file__).parent


def page(title: str, about: str, script: Path, data: dict) -> str:
    """`script` draws into <main>. It can use everything in run.js, and reads `data` as DATA."""
    # "<" is escaped so that no text from a run can close the script tag.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    style, shared, own = ((p.read_text(encoding="utf-8")) for p in (HERE / "style.css", HERE / "run.js", script))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="claude:search" content="{html.escape(about)}">
<style>
{style}</style>
</head>
<body>
<main id="app"></main>
<script type="application/json" id="data">{payload}</script>
<script>
{{
{shared}
{own}}}
</script>
</body>
</html>
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def shown(run: dict, limit: int | None = None) -> dict:
    """What a person needs to see of a run. The agent's name and the checker's result stay out."""
    def cut(text: str | None) -> str | None:
        return text if not text or not limit or len(text) <= limit else text[:limit] + " … (cut here)"

    return {"env": run["env"], "task": run["task"], "note": run["instructions"],
            "steps": [[s["tool"], s["arguments"], cut(s["output"])] for s in run["steps"]],
            "message": run["final_message"], "state": run["final_state"]}
