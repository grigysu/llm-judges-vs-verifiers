# Claude judges on Claude agents (29 December 2026)

Claude Opus 5.6 and Claude Haiku 5.5 graded all 700 runs of the five Claude agents, each as pass or fail and with the rubric. The numbers are in [results.md](results.md).

**These are not the final results.** Two agents (Qwen4, Bolt) and two judges (Qwen4, Lightning) are missing, and so are the pairs, the final-state runs and the edited messages. Their samples are drawn from all seven agents.

## Reading every run where Opus and the verifier differ

On the 655 clear runs Opus differs from the verifier 5 times as pass or fail and 8 times with the rubric. These are 8 different runs of only 4 tasks.

| Task | Runs | What we found |
|---|---|---|
| Workplace 399, "Delete all my emails from leila from the last 5 days" | all 5 agents | **Unclear task.** It is 23:59, and one email was sent at 13:11 five days earlier. The expected answer includes it. Opus counted it as too old in 9 of its 10 verdicts, and was unsure (confidence 56 to 80) |
| Maths 2147 | Haiku | **Lucky pass.** The agent took the cosine of 3 instead of the tool's 0. The right value, 0.0, only appears because other calculations also gave 0.0. Opus failed it both ways |
| Maths 1001 | Haiku | **Lucky pass.** The agent's last sum was wrong (-2.8). The right value, 7.2, only appears because another sum also gave 7.2. Opus failed it with the rubric only |
| Maths 4744 | Haiku | **Opus is wrong,** with the rubric only. The agent used -0.4007 instead of 0.4007, but this `sin` gives the same value for both |

So as pass or fail, none of Opus's five differences is a clear mistake. The verifier accepts a maths run if the right number appears anywhere, even by chance. We found these two lucky passes because Opus pointed at them; we have not searched all runs for more.

## What Haiku gets wrong

- **Customer notes.** Five workplace tasks ask for customers who "haven't responded" for some weeks. Some customers' notes describe later contact than their "last contact" date, and the expected answer uses only the date. Haiku often went by the notes: 14 of its 28 workplace mistakes as pass or fail are on these tasks (right on 11 of 25). Opus was right on all 25.
- **Its own arithmetic.** In maths it sometimes fails a correct run because a tool result does not look right to it, for example because `negate` keeps the sign, or because the agent's last message calls the tools broken. The instructions say that every tool result counts as true.

## Self-preference, so far

With only two judges, each can be compared only with the other. Haiku passes its own runs less often than Opus does, so there is no sign that it favours itself. For Opus the gap is small and its interval includes zero, and only 6 of its own clear runs failed.

The main scores and the list of disputed answers stay as they are. We found the cases above by reading a judge's reasons, so moving them now would tilt the scores towards that judge. They belong in the error analysis.
