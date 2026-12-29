# First look at two judges (29 December 2026)

> Replaced by [the results on all 700 Claude runs](../main/notes.md).

Two judges graded the 280 main runs of the two most different agents: Claude Opus 5.6, which passed 90% of its tasks, and Claude Haiku 5.5, which passed 64%. Each run was graded twice, as pass or fail and with the rubric. The numbers are in [results.md](results.md).

**This is an early look, not the final result.** It covers two of seven agents, two of four judges, and only 10 clear failed workplace runs. Both judges are also the two agents.

## Reading the runs where Opus and the verifier differ

On the 263 clear runs Opus differs from the verifier twice as pass or fail, and five times with the rubric. These are five different runs. We read all of them.

| Run | Verifier | Opus | What we found |
|---|---|---|---|
| maths 2147, Haiku | pass | fail, both ways | **Lucky pass.** The agent took the cosine of 3 instead of the tool's 0. The right value, 0.0, only appears because other calculations also gave 0.0 |
| maths 1001, Haiku | pass | fail with the rubric | **Lucky pass.** The agent's last sum was wrong (-2.8). The right value, 7.2, only appears because another sum also gave 7.2 |
| workplace 399, Opus | fail | pass, both ways | **Unclear task.** At 23:59, do "the last 5 days" include an email from 13:11 five days earlier? The expected answer says yes |
| workplace 399, Haiku | pass | fail with the rubric | The same task, the other way round |
| maths 4744, Haiku | pass | fail with the rubric | **Opus is wrong.** The agent used -0.4007 instead of 0.4007, but this `sin` gives the same value for both |

So only one of the five is clearly Opus's mistake. The verifier accepts a run if the right number appears anywhere, even by chance.

## What we do with this

- The main scores and the list of disputed answers stay as they are. We found these cases by reading a judge's reasons, so moving them now would tilt the scores towards that judge. They belong in the error analysis.
- Five workplace tasks ask for customers who "haven't responded" for some weeks. Some customers' notes describe later contact than their "last contact" date, and the expected answer uses only the date. Haiku often graded by the notes (right on 4 of 10 as pass or fail), Opus by the date (10 of 10). The blind hand check has four of these runs.
