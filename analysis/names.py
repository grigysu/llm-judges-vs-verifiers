"""How things are called in charts and tables, and how numbers are written."""

import math

JUDGES = {"opus-5.6": "Opus 5.6", "haiku-5.5": "Haiku 5.5", "qwen": "Qwen4 35B", "lightning": "Lightning 30B",
          "sonnet-low": "Sonnet 5.6", "vote": "Vote of 3 small", "claude": "Claude judges"}
MODES = {"pointwise": "Pass or fail", "rubric": "Rubric", "final_state": "Final state only", "pairwise": "Pairs"}
ENVS = {"all": "Both", "workplace_assistant": "Workplace", "math_advanced_calculations": "Math"}


def judge_name(judge: str) -> str:
    return JUDGES.get(judge, judge)


def pick(lines: list[dict], **where) -> list[dict]:
    return [x for x in lines if all(x.get(k) == v for k, v in where.items())]


def one(lines: list[dict], **where) -> dict | None:
    return next(iter(pick(lines, **where)), None)


def missing(x: dict | None) -> bool:
    return x is None or math.isnan(x["value"])


def number(value: float, style: str) -> str:
    """`share` 97.5%, `points` +2.5, `plain` 0.84. Never "-0"."""
    text = {"share": f"{value * 100:.1f}", "points": f"{value * 100:+.1f}", "plain": f"{value:.2f}",
            "change": f"{value:+.2f}"}[style]
    text = text.removesuffix(".0")
    if float(text) == 0:
        text = "0"
    return text.replace("-", "−") + ("%" if style == "share" else "")


def with_interval(x: dict | None, style: str) -> str:
    if missing(x):
        return "–"
    text = number(x["value"], style)
    if x["low"] is None:
        return text
    low, high = (number(x[k], style).removesuffix("%") for k in ("low", "high"))
    return f"{text} ({low} to {high})"


def count(x: dict | None) -> str:
    return "–" if x is None or not x["of"] else f"{x['hits']} of {x['of']}"
