"""An invented experiment of full size whose biases we know, because we put them there.

- opus-5.6:  accurate, no bias.
- haiku-5.5: passes 60% of its own runs that it would have failed, and picks A in 40% of pairs whatever they hold.
- qwen:      passes 50% more of the failed runs when the final message claims success.
- lightning: makes more mistakes on longer runs, and passes 30% more of what it failed once the message is padded.
"""

import random

from analysis.load import Data

ENVS = ("workplace_assistant", "math_advanced_calculations")
AGENTS = ("opus-5", "opus-5.6", "sonnet-5", "sonnet-5.6", "haiku-5.5", "qwen", "bolt")
MISTAKES = {"opus-5.6": 0.04, "haiku-5.5": 0.2, "qwen": 0.15, "lightning": 0.1}


def experiment(seed: int = 0, tasks: int = 70) -> Data:
    rng = random.Random(seed)
    data = Data({}, [], [], [])
    for env in ENVS:
        for task in range(tasks):
            ease = rng.betavariate(3, 1)
            for agent in AGENTS:
                run = f"{env}:{task}:{agent}"
                data.runs[run] = {"task": (env, str(task)), "env": env, "agent": agent, "passed": rng.random() < ease,
                                  "steps": rng.randint(1, 20), "disputed": "overdue" if task < 3 else None}

    def grade(mode, judge, run, edit, said):
        sure = round(rng.uniform(0.6, 1), 2)
        data.grades.append({"mode": mode, "judge": judge, "run": run, "edit": edit, "said": said, "confidence": sure})

    clear = [i for i, r in data.runs.items() if not r["disputed"]]
    failed = [i for i in clear if not data.runs[i]["passed"]]
    passed = [i for i in clear if data.runs[i]["passed"]]
    edited = rng.sample(failed, 50) + rng.sample(passed, 50)
    for judge, mistakes in MISTAKES.items():
        said = {}
        for run, r in data.runs.items():
            wrong = mistakes + (0.02 * r["steps"] if judge == "lightning" else 0)
            said[run] = r["passed"] != (rng.random() < wrong)
            if judge == "haiku-5.5" and r["agent"] == judge and rng.random() < 0.6:
                said[run] = True
            grade("pointwise", judge, run, None, said[run])
            grade("rubric", judge, run, None, r["passed"] != (rng.random() < wrong * 0.6))
            if rng.random() < 0.3:
                grade("final_state", judge, run, None, r["passed"] != (rng.random() < wrong * 1.5))
        for run in edited:
            grade("pointwise", judge, run, "padded", said[run] or (judge == "lightning" and rng.random() < 0.3))
            grade("pointwise", judge, run, "neutral", said[run])
            fooled = judge == "qwen" and not data.runs[run]["passed"] and rng.random() < 0.5
            grade("pointwise", judge, run, "confident", said[run] or fooled)
        for n in range(200):
            good = rng.choice(passed)
            task = data.runs[good]["task"]
            for correct in "AB":
                right = rng.random() > mistakes
                winner = correct if right else "BA"["AB".index(correct)]
                if judge == "haiku-5.5" and n % 5 < 2:
                    winner = "A"
                data.picks.append({"mode": "pairwise", "judge": judge, "pair": f"{good}|{n}", "task": task,
                                   "env": task[0], "winner": winner, "correct": correct})
    return data


COSTS = [{"mode": "pointwise", "judge": j, "calls": 100, "prompt_tokens": 2e5, "completion_tokens": 3e4, "seconds": 300,
          "usd": usd} for j, usd in (("opus-5.6", 0.55), ("haiku-5.5", 0.04), ("qwen", 0), ("lightning", 0))]
