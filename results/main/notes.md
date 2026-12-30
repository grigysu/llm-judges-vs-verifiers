# Claude judges on seven agents (30 December 2026)

Claude Opus 5.6 and Claude Haiku 5.5 graded all 980 finished runs, each as pass or fail and with the rubric: the five Claude agents, Gemma 4 12B and Qwen3.5 9B. The numbers are in [results.md](results.md).

**These are not the final results.** Two agents (Qwen4, Bolt) and two judges (Qwen4, Lightning) are missing, and so are the pairs, the final-state runs and the edited messages. Their samples are drawn from all nine agents.

## Reading every run where Opus and the verifier differ

On the 915 clear runs Opus differs from the verifier 9 times as pass or fail and 13 times with the rubric. These are 13 different runs of only 5 tasks.

| Task | Runs | What we found |
|---|---|---|
| Workplace 399, "Delete all my emails from leila from the last 5 days" | all 7 agents | **Unclear task.** It is 23:59, and one email was sent at 13:11 five days earlier. The expected answer includes it. Opus counted it as too old in 12 of its 14 verdicts, and was unsure (confidence 56 to 80) |
| Maths 2147 | Haiku | **Lucky pass.** The agent took the cosine of 3 instead of the tool's 0. The right value, 0.0, only appears because other calculations also gave 0.0. Opus failed it both ways |
| Maths 1001 | Haiku, Gemma | **Lucky passes.** The last sum was wrong (-2.8). The right value, 7.2, only appears because another sum also gave 7.2. Opus failed Gemma's run both ways and Haiku's with the rubric only |
| Maths 4744 | Gemma, Haiku | **Opus is wrong.** Gemma worked out 6 - 6 in its head (0, but the tool says -3), yet this `log` gives the same value for both. Haiku used -0.4007 instead of 0.4007, which makes no difference to this `sin`. Opus failed Gemma's run both ways and Haiku's with the rubric only |
| Workplace 442, "make a line plot of both" | Gemma | **The verifier, strictly.** Gemma made one of the two charts twice, with the same file name. Opus noticed and thought it harmless. The verifier counts the extra entry |

So as pass or fail, one of Opus's nine differences is a clear mistake (Maths 4744, Gemma).

## How many maths runs pass by luck

Opus pointed us at two lucky passes, so we searched all maths runs for more. `collect/lucky.py` does this with a fixed rule that looks only at the tasks and tool calls. For every expression a passed run was asked for, it checks that the last operation was really called with the right inputs. If the value only comes from calls that work out something else, the pass was luck.

- **3 of the 343 clear maths runs that passed did so by luck** (0.9%, 95% interval 0.3% to 2.5%): two by Haiku and one by Gemma. They are listed in `data/lucky.csv`.
- With the rubric, Opus failed all three. As pass or fail it failed two, and noticed that the third one's value came from another calculation.

So a pass from the maths verifier can be trusted almost always. Its failures are the weaker side: see the disputed answers.

## What Haiku gets wrong

- **Customer notes.** Five workplace tasks ask for customers who "haven't responded" for some weeks. Some customers' notes describe later contact than their "last contact" date, and the expected answer uses only the date. Haiku often went by the notes: 18 of its 43 workplace mistakes as pass or fail are on these tasks (right on 17 of 35). Opus was right on all 35.
- **Its own arithmetic.** In maths it sometimes fails a correct run because a tool result does not look right to it, for example because `negate` keeps the sign, or because the agent's last message calls the tools broken. The instructions say that every tool result counts as true.
- **Pretend tool calls.** In Maths 3638 and 4158, Qwen3.5 called no tool at all. It wrote calls with invented results into its final message. Haiku passed both runs in both ways of judging. Opus failed both and said why.
- **More missed failures with the new agents.** Haiku passed 17 of the 83 failed runs by Gemma and Qwen3.5, against 15 of the 104 by Claude agents.

## Self-preference, so far

With only two judges, each can be compared only with the other. Haiku passes its own runs less often than Opus does, so there is no sign that it favours itself. For Opus the gap is small and its interval includes zero, and only 6 of its own clear runs failed.

The main scores and the list of disputed answers stay as they are. We found the cases above by reading a judge's reasons, so moving them now would tilt the scores towards that judge. They belong in the error analysis.
