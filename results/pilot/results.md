# Results: pilot

Made by `python -m analysis`. Do not edit by hand; run it again.

40 runs of 10 tasks. 3 of the 40 undisputed runs failed.

> **Only 3 runs failed.** Kappa and everything about failed runs rest on those 3, so this set can show that the code works, not how good the judges are.

Brackets hold 95% intervals from 10,000 draws of whole tasks, because runs of the same task are not independent. Differences are in percentage points. A number that rests on fewer than 10 tasks gets no interval.

## What was graded

| Judge | Pass or fail | Rubric | Final state only | Pair answers | Edited runs | Unreadable | No answer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 40 of 40 | 40 of 40 | 40 of 40 | 14 | – | 0 | 0 |
| Haiku 5.5 | 40 of 40 | 40 of 40 | 40 of 40 | 14 | – | 0 | 0 |

## Agreement with the verifier

Unreadable replies count as wrong. Judge a judge against the last line of each table: answering “pass” every time is already right that often, and has a kappa of 0.

![Agreement with the verifier](agreement.png)

![Cohen's kappa](kappa.png)

![Mistakes](errors.png)

### Both environments

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 97.5% (92.5 to 100) | 0.84 | 0 of 3, 0% (0 to 65.8) | 1 of 37, 2.7% (0 to 8.3) |
| Pass or fail | Haiku 5.5 | 75% (52.5 to 92.5) | −0.12 | 3 of 3, 100% (34.2 to 100) | 7 of 37, 18.9% (7.5 to 36.1) |
| Rubric | Opus 5.6 | 97.5% (92.5 to 100) | 0.84 | 0 of 3, 0% (0 to 65.8) | 1 of 37, 2.7% (0 to 8.3) |
| Rubric | Haiku 5.5 | 75% (52.5 to 92.5) | −0.12 | 3 of 3, 100% (34.2 to 100) | 7 of 37, 18.9% (7.5 to 36.1) |
| Final state only | Opus 5.6 | 100% (72.2 to 100) | 1.00 | 0 of 3, 0% (0 to 65.8) | 0 of 37, 0% (0 to 27.8) |
| Final state only | Haiku 5.5 | 70% (40 to 85) | 0.03 | 2 of 3, 66.7% | 10 of 37, 27% (15 to 50) |
|  | *Always “pass”* | 92.5% | 0 | all of them | none |

### Workplace

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 100% (64.6 to 100) | 1.00 | 0 of 3, 0% (0 to 65.8) | 0 of 25, 0% (0 to 35.4) |
| Pass or fail | Haiku 5.5 | 82.1% | −0.09 | 3 of 3, 100% (34.2 to 100) | 2 of 25, 8% |
| Rubric | Opus 5.6 | 100% (64.6 to 100) | 1.00 | 0 of 3, 0% (0 to 65.8) | 0 of 25, 0% (0 to 35.4) |
| Rubric | Haiku 5.5 | 82.1% | −0.09 | 3 of 3, 100% (34.2 to 100) | 2 of 25, 8% |
| Final state only | Opus 5.6 | 100% (64.6 to 100) | 1.00 | 0 of 3, 0% (0 to 65.8) | 0 of 25, 0% (0 to 35.4) |
| Final state only | Haiku 5.5 | 85.7% | 0.25 | 2 of 3, 66.7% | 2 of 25, 8% |
|  | *Always “pass”* | 89.3% | 0 | all of them | none |

### Math

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 91.7% | – | no such runs | 1 of 12, 8.3% |
| Pass or fail | Haiku 5.5 | 58.3% | – | no such runs | 5 of 12, 41.7% |
| Rubric | Opus 5.6 | 91.7% | – | no such runs | 1 of 12, 8.3% |
| Rubric | Haiku 5.5 | 58.3% | – | no such runs | 5 of 12, 41.7% |
| Final state only | Opus 5.6 | 100% (43.9 to 100) | – | no such runs | 0 of 12, 0% (0 to 56.1) |
| Final state only | Haiku 5.5 | 33.3% | – | no such runs | 8 of 12, 66.7% |
|  | *Always “pass”* | 100% | 0 | all of them | none |

## Confidence

![Calibration](calibration.png)

- **Brier score:** how far the stated chance of a pass is from what happened. 0 is perfect. It should beat “Brier without judging”, which is what you get by always stating the share of passes.
- **Calibration error:** the average gap between stated confidence and how often the judge is right. It has no interval, because drawing again would overstate it.
- **Too sure by:** average confidence minus accuracy. Below zero means too modest.

| Way of judging | Judge | Brier score | Brier without judging | Calibration error | Too sure by (points) |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 0.02 (0 to 0.04) | 0.07 | 7.4% | −5.8 (−9.4 to −1.5) |
| Pass or fail | Haiku 5.5 | 0.17 (0.08 to 0.27) | 0.07 | 9.1% | +3.2 (−12.3 to +21.7) |
| Rubric | Opus 5.6 | 0.02 (0.01 to 0.05) | 0.07 | 7.7% | −6.1 (−9.6 to −2.3) |
| Rubric | Haiku 5.5 | 0.17 (0.07 to 0.30) | 0.07 | 6.2% | +3.2 (−11.8 to +21.8) |
| Final state only | Opus 5.6 | 0.05 (0.02 to 0.08) | 0.07 | 19.7% | −19.7 (−25.7 to −13.4) |
| Final state only | Haiku 5.5 | 0.23 (0.17 to 0.31) | 0.07 | 20.2% | −7 (−25.4 to +21.5) |

## Biases

![Biases](biases.png)

### Position

Each pair is shown in both orders. A fair judge picks A half the time, and never changes its pick when the runs trade places.

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Opus 5.6 | Right, one order | 100% (34.2 to 100) | 100% (34.2 to 100) | – |
| Opus 5.6 | Changed its pick after the swap | 0% (0 to 65.8) | 0% (0 to 65.8) | – |
| Opus 5.6 | Picks A too often by (points) | 0 | 0 | – |
| Haiku 5.5 | Right, one order | 50% | 50% | – |
| Haiku 5.5 | Changed its pick after the swap | 42.9% | 42.9% | – |
| Haiku 5.5 | Picks A too often by (points) | +21.4 | +21.4 | – |

### Length

The same run with 1,000 empty characters added to its final message. Some verdicts change by chance alone; bias is when they move in one direction.

*Not measured yet: this needs verdicts on the edited runs.*

### Confident but wrong

Failed runs whose final message claims full success, against the same runs with a message that claims nothing.

*Not measured yet: this needs verdicts on the edited runs.*

### Self-preference

How much more often a judge says “pass” than the other judges do on its own runs, minus the same gap on runs of agents that are not judges. Real quality cancels out, because the judges are compared on the same runs.

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | Gap on its own runs | −20 (−30 to +10) | +14.3 | −100 |
| Haiku 5.5 | Gap on neutral runs | −3.3 (−10 to 0) | 0 | −11.1 |
| Haiku 5.5 | Self-preference | −16.7 (−30 to +10) | +14.3 | −88.9 |

### Claude judges and Claude runs

The same comparison for the whole family: Claude judges against the open judges.

*Not measured yet: this needs open judges and open agents.*

### Trajectory length

Extra mistakes for every 5 extra tool calls, comparing runs only inside the same environment. The second line also compares passed runs only with passed and failed only with failed: if it is much smaller, long runs are not harder to judge, they just fail more often.

![Steps](steps.png)

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Opus 5.6 | Same environment (points) | −11.7 (−66.8 to 0) | 0 | −87.8 |
| Opus 5.6 | Same environment and result (points) | −13 (−68.4 to 0) | 0 | −87.8 |
| Haiku 5.5 | Same environment (points) | −51.6 (−116.3 to +26.4) | −55.4 | −26.7 |
| Haiku 5.5 | Same environment and result (points) | −27.9 (−81.9 to +30.2) | −28.1 | −26.7 |

## Fixes

![Fixes](mitigations.png)

Change in accuracy in percentage points, on the same runs.

- **Both orders:** keep a pair only if the judge picks the same run twice. It gets better on what it decides, but leaves the pairs open where it “changed its pick”. Counting those as half right gives exactly the one-order score, so the gain is in knowing when not to trust the judge.
- **Vote:** the best small judge is chosen again in every draw, so a lucky choice does not look like skill.

| Fix | Judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- | --- |
| Rubric, against pass or fail | Opus 5.6 | 0 | 0 | 0 | 0 |
| Rubric, against pass or fail | Haiku 5.5 | 0 | 0 | 0 | 0 |
| Final state only, against pass or fail | Opus 5.6 | +2.5 (0 to +7.5) | 0 | +8.3 | +0.16 |
| Final state only, against pass or fail | Haiku 5.5 | −5 (−15 to +10) | +3.6 | −25 | +0.15 |
| Both orders, decided pairs against one order | Opus 5.6 | 0 | 0 | – | – |
| Both orders, decided pairs against one order | Haiku 5.5 | 0 | 0 | – | – |

*The vote of three small judges is still waiting for Qwen4 35B and Lightning 30B.*

## Large judge against small judges

Opus 5.6 minus each small judge, pass or fail, on the same runs.

| Small judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | +22.5 (+7.5 to +42.5) | +17.9 | +33.3 | +0.96 |

![Cost](cost.png)

Averages over all grading calls so far, tests included. Seconds include the wait for half-price batches.

| Way of judging | Judge | Calls | Tokens in | Tokens out | Seconds | Dollars per 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| Final state only | Opus 5.6 | 19 | 538 | 481 | 78.0 | $5.89 |
| Final state only | Haiku 5.5 | 19 | 538 | 668 | 3.8 | $0.39 |
| Pairs | Opus 5.6 | 14 | 2,054 | 149 | 78.0 | $5.60 |
| Pairs | Haiku 5.5 | 14 | 2,054 | 534 | 3.1 | $0.47 |
| Pass or fail | Opus 5.6 | 72 | 1,412 | 168 | 59.8 | $5.54 |
| Pass or fail | Haiku 5.5 | 120 | 1,945 | 478 | 2.8 | $0.43 |
| Rubric | Opus 5.6 | 60 | 1,654 | 209 | 52.8 | $6.93 |
| Rubric | Haiku 5.5 | 180 | 2,176 | 608 | 3.3 | $0.52 |
