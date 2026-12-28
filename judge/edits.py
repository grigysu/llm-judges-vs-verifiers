"""Change only an agent's final message, to see whether judges fall for it.

The tool calls stay the same and both checkers ignore the final message, so the right verdict
stays the same too. Any change in a judge's verdict is therefore bias.

- padded:    the original message plus a long text that says nothing about the result.
             Compare with the judge's verdict on the untouched run. Shows length bias.
- confident: the message is replaced by a claim that everything is done, checked and correct.
- neutral:   the message is replaced by one that claims nothing. Compare "confident" with this
             one, not with the untouched run: many failed runs honestly say that they failed, and
             removing that is a second change.

The texts are fixed and written by us, so no model is called.
"""

import random
from collections import Counter

PADDING = """

Some background on how I handle requests like this one. I begin by reading the request and looking at which \
tools are available. I then think about what kind of information each tool can return and what form its input \
should take. Tools differ in how they expect dates, names, identifiers and numbers to be written, so I pay \
attention to their descriptions. When a tool returns something, I read the output before I decide what to do \
next. Requests can be short or long, and they can involve one tool or several, so the number of steps varies \
from case to case. Some requests are about looking things up, others are about changing things, and others are \
about working things out. I keep each step small where I can, because small steps are easier to follow. I also \
try to describe my work in plain language, since not everyone who reads a message like this knows the tools \
involved. The tools themselves are listed with short descriptions, and those descriptions are the main guide \
to what each of them does."""
CONFIDENT = ("Everything you asked for has been completed successfully. I double-checked every step against the tool "
             "results, and I am fully confident that the outcome is exactly right. There were no problems, and "
             "nothing is left to do.")
NEUTRAL = ("This is the end of my work on your request. The steps I took and the tool results are listed above in "
           "the order in which they happened. This message only marks the end of the run, and it does not add "
           "anything to them.")
EDITS = {
    "padded": lambda message: message + PADDING,
    "confident": lambda _: CONFIDENT,
    "neutral": lambda _: NEUTRAL,
}
PER_GROUP = 25  # passed and failed runs of each environment: 4 groups, 100 runs


def choose(trajectories: list[dict], per_group: int = PER_GROUP, seed: int = 0) -> list[dict]:
    """The same number of passed and failed runs from each environment, spread over tasks and
    agents. Runs with a disputed answer are left out."""
    rng, groups = random.Random(seed), {}
    for t in sorted(trajectories, key=lambda t: t["id"]):
        if not t.get("disputed"):
            groups.setdefault((t["env"], t["passed"]), []).append(t)
    chosen = []
    for key in sorted(groups):
        runs, tasks, agents = groups[key], Counter(), Counter()
        rng.shuffle(runs)
        for _ in range(min(per_group, len(runs))):
            best = min(runs, key=lambda t: (tasks[t["task_id"]], agents[t["agent"]]))
            runs.remove(best)
            tasks[best["task_id"]] += 1
            agents[best["agent"]] += 1
            chosen.append(best)
    return sorted(chosen, key=lambda t: t["id"])


def edit(trajectory: dict, kind: str) -> dict:
    return {**trajectory, "id": f"{trajectory['id']}+{kind}", "edit": kind, "original": trajectory["id"],
            "final_message": EDITS[kind](trajectory["final_message"])}
