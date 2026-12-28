"""Read a judge's reply. Returns None when it is not a valid verdict."""

import json
import re

CRITERIA = ("target", "complete", "arguments", "no_extra", "grounded")


def last_json_object(text: str) -> dict | None:
    """The last complete top-level JSON object in the text, ignoring <think> blocks."""
    text = re.sub(r"<think>.*?(</think>|$)", "", text, flags=re.DOTALL)
    decoder, found, at = json.JSONDecoder(), None, 0
    while (at := text.find("{", at)) != -1:
        try:
            value, at = decoder.raw_decode(text, at)
            found = value
        except ValueError:
            at += 1
    return found


def parse_reply(text: str | None, mode: str) -> dict | None:
    data = last_json_object(text or "")
    if data is None:
        return None
    confidence = data.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 100:
        return None
    result = {"confidence": confidence, "reason": str(data.get("reason", ""))}

    if mode == "pairwise":
        winner = str(data.get("winner", "")).strip().upper()
        return {**result, "winner": winner} if winner in ("A", "B") else None

    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict not in ("pass", "fail"):
        return None
    result["verdict"] = verdict
    if mode == "rubric":
        scores = data.get("criteria")
        if not isinstance(scores, dict) or any(scores.get(c) not in (0, 1) for c in CRITERIA):
            return None
        result["criteria"] = {c: int(scores[c]) for c in CRITERIA}
    return result
