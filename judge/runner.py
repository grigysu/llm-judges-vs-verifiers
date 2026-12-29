"""Build judge prompts, send them through the gateway and collect verdicts."""

import asyncio
import hashlib
import json
import random
from collections import Counter
from itertools import product
from pathlib import Path
from string import Template

import httpx

from .parse import parse_reply

MODES = ("pointwise", "rubric", "pairwise", "final_state")
PROMPTS = Path(__file__).parent / "prompts"
MAX_TOKENS = 4096
RECONNECT = (1, 3, 10, 30)  # seconds between tries when the connection to the gateway breaks
FIX_REPLY = "That was not a valid reply. Answer again with only the JSON object described above."


def _prompt(name: str, **values: str) -> str:
    return Template((PROMPTS / f"{name}.md").read_text(encoding="utf-8")).substitute(values).strip()


def render_run(t: dict) -> str:
    lines = []
    for n, step in enumerate(t["steps"], 1):
        output = "(no result)" if step["output"] is None else step["output"]
        lines.append(f"Step {n}: {step['tool']}({step['arguments']})\nResult: {output}")
    lines.append(f"Final message: {t['final_message'] or '(none)'}")
    return "\n\n".join(lines)


def build_messages(mode: str, t: dict, other: dict | None = None) -> list[dict]:
    """`t` is the run to grade. For pairwise, `t` is shown as A and `other` as B."""
    values = {
        "instructions": t["instructions"] or "(none)",
        "task": t["task"],
        "tools": "\n".join(f"- {x['name']}: {x['description']}" for x in t["tools"]),
    }
    if mode == "pairwise":
        values |= {"run_a": render_run(t), "run_b": render_run(other)}
    elif mode == "final_state":
        if not t.get("final_state"):
            raise ValueError(f"{t['id']} has no final_state; it must be saved when rollouts are collected")
        values["final_state"] = t["final_state"]
    else:
        values["run"] = render_run(t)
    environment = _prompt(f"env_{t['env']}")
    return [{"role": "system", "content": _prompt("system", environment=environment)},
            {"role": "user", "content": _prompt(mode, **values)}]


def build_pairs(trajectories: list[dict], limit: int, seed: int = 0) -> list[tuple[dict, dict]]:
    """Pairs of one passing and one failing run of the same task, spread over tasks. Runs with a
    disputed answer are left out: which of the two passed would be disputed too."""
    tasks: dict[tuple, list[dict]] = {}
    for t in sorted(trajectories, key=lambda t: t["id"]):
        if t.get("disputed"):
            continue
        tasks.setdefault((t["env"], t["task_id"]), []).append(t)
    rng = random.Random(seed)
    options = []
    for runs in tasks.values():
        pairs = list(product([r for r in runs if r["passed"]], [r for r in runs if not r["passed"]]))
        rng.shuffle(pairs)
        options.append(pairs)
    rng.shuffle(options)
    chosen = []
    while len(chosen) < limit and any(options):  # one pair per task, then a second round
        chosen += [pairs.pop() for pairs in options if pairs]
    return chosen[:limit]


def representative(trajectories: list[dict], limit: int, seed: int = 0) -> list[dict]:
    """A smaller copy of the whole set: every agent keeps its share of passed and failed runs in each
    environment, and the runs cover as many tasks as possible. So results on it can be compared with
    results on all runs. Runs with a disputed answer are left out."""
    clear = sorted((t for t in trajectories if not t.get("disputed")), key=lambda t: t["id"])
    if len(clear) <= limit:
        return clear
    rng, groups = random.Random(seed), {}
    rng.shuffle(clear)
    for t in clear:
        groups.setdefault((t["env"], t["agent"], t["passed"]), []).append(t)
    share = {key: limit * len(runs) / len(clear) for key, runs in groups.items()}
    size = {key: int(s) for key, s in share.items()}
    for key in sorted(share, key=lambda k: (size[k] - share[k], k))[:limit - sum(size.values())]:
        size[key] += 1  # the places lost by rounding down go to the largest remainders
    chosen, used = [], Counter()
    for key in sorted(groups, key=lambda k: (len(groups[k]), k)):  # small groups choose their tasks first
        for _ in range(size[key]):
            best = min(groups[key], key=lambda t: used[t["env"], t["task_id"]])
            groups[key].remove(best)
            used[best["env"], best["task_id"]] += 1
            chosen.append(best)
    return sorted(chosen, key=lambda t: t["id"])


def build_jobs(mode: str, trajectories: list[dict], pairs: int = 200, seed: int = 0,
               final_states: int = 300) -> list[dict]:
    """One job per judge call: the messages, plus what is needed to score the answer."""
    if mode == "final_state":
        trajectories = representative(trajectories, final_states, seed)
    if mode != "pairwise":
        return [{"id": t["id"], "env": t["env"], "task_id": t["task_id"], "agent": t["agent"], "passed": t["passed"],
                 "disputed": t.get("disputed"), "edit": t.get("edit"), "original": t.get("original"),
                 "messages": build_messages(mode, t)} for t in trajectories]
    jobs = []
    for good, bad in build_pairs(trajectories, pairs, seed):
        for a, b in ((good, bad), (bad, good)):
            jobs.append({"id": f"{good['id']}|{bad['id']}", "env": good["env"], "task_id": good["task_id"],
                         "agent_a": a["agent"], "agent_b": b["agent"], "correct": "A" if a is good else "B",
                         "messages": build_messages(mode, a, b)})
    return jobs


async def _post(client: httpx.AsyncClient, url: str, body: dict) -> httpx.Response:
    """Windows drops some connections when hundreds open at once, so try those again. This never
    pays twice: the gateway joins a repeated request to the one still running, or to its saved reply."""
    for wait in RECONNECT:
        try:
            return await client.post(url, json=body, timeout=None)  # the gateway decides how long to wait
        except httpx.TransportError:
            await asyncio.sleep(wait * random.uniform(0.5, 1.5))
    return await client.post(url, json=body, timeout=None)


async def ask(client: httpx.AsyncClient, base_url: str, judge: str, mode: str, job: dict) -> dict:
    """Ask once, and once more if the reply cannot be read."""
    row = {"judge": judge, "mode": mode, **{k: v for k, v in job.items() if k != "messages"},
           "valid": False, "asked": 0, "error": None, "raw": []}
    messages = job["messages"]
    while row["asked"] < 2 and not row["valid"]:
        row["asked"] += 1
        try:
            reply = await _post(client, f"{base_url}/r/judge-{mode}/0/v1/chat/completions",
                                {"model": judge, "messages": messages, "temperature": 0, "max_tokens": MAX_TOKENS})
            data = reply.json()
        except (httpx.HTTPError, ValueError) as e:
            row["error"] = f"{type(e).__name__}: {e}"
            break
        if reply.status_code != 200:
            row["error"] = data["error"]["message"]
            break
        choice = data["choices"][0]
        text = choice["message"].get("content") or ""
        row["raw"].append(text)
        row["finish_reason"] = choice.get("finish_reason")
        if parsed := parse_reply(text, mode):
            row |= {"valid": True, **parsed}
        messages = [*messages, {"role": "assistant", "content": text or "(empty)"},
                    {"role": "user", "content": FIX_REPLY}]
    return row


async def run_judge(client: httpx.AsyncClient, base_url: str, judge: str, mode: str, jobs: list[dict],
                    concurrency: int = 1000) -> list[dict]:
    """Hand everything to the gateway at once: it does the pacing, and it needs to see all
    calls together to send them as one half-price batch."""
    limit = asyncio.Semaphore(concurrency)

    async def one(job: dict) -> dict:
        async with limit:
            return await ask(client, base_url, judge, mode, job)

    return list(await asyncio.gather(*(one(job) for job in jobs)))


def is_right(row: dict) -> bool:
    if row["mode"] == "pairwise":
        return row["winner"] == row["correct"]
    return (row["verdict"] == "pass") == row["passed"]


# The judges' instructions are locked: changing them after seeing scores would be tuning to the answers.
FROZEN = Path(__file__).parent / "frozen.json"
EXAMPLE = {"id": "example", "instructions": "i", "task": "t", "tools": [{"name": "n", "description": "d"}],
           "steps": [{"tool": "n", "arguments": "{}", "output": "o"}, {"tool": "n", "arguments": "{}", "output": None}],
           "final_message": "m", "final_state": "s"}


def fingerprint() -> str:
    """Changes if anything a judge is told changes: any prompt, how a run is shown, the reply limit."""
    environments = sorted(p.stem.removeprefix("env_") for p in PROMPTS.glob("env_*.md"))
    told = [build_messages(mode, {**EXAMPLE, "env": env}, {**EXAMPLE, "env": env})
            for env in environments for mode in MODES]
    text = json.dumps([environments, told, FIX_REPLY, MAX_TOKENS], ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def frozen_problem() -> str | None:
    if fingerprint() == json.loads(FROZEN.read_text(encoding="utf-8"))["fingerprint"]:
        return None
    return ("The judges' instructions are not the locked ones, so these verdicts could not be compared with the "
            "others. Undo the change in judge/ with: git checkout judge")
