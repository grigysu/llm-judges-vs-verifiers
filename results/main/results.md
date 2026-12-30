# Results: main

Made by `python -m analysis`. Do not edit by hand; run it again.

980 runs of 140 tasks. 187 of the 915 undisputed runs failed.

Brackets hold 95% intervals from 10,000 draws of whole tasks, because runs of the same task are not independent. Differences are in percentage points. A number that rests on fewer than 10 tasks gets no interval.

## What was graded

| Judge | Pass or fail | Rubric | Final state only | Pair answers | Edited runs | Unreadable | No answer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 980 of 980 | 980 of 980 | – | – | – | 0 | 0 |
| Haiku 5.5 | 980 of 980 | 980 of 980 | – | – | – | 1 | 0 |

65 runs have a disputed answer. They appear only in the table of disputed answers.

## Agreement with the verifier

Unreadable replies count as wrong. Judge a judge against the last line of each table: answering “pass” every time is already right that often, and has a kappa of 0.

![Agreement with the verifier](agreement.png)

![Cohen's kappa](kappa.png)

![Mistakes](errors.png)

### Both environments

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99% (97.6 to 99.9) | 0.97 (0.93 to 1.00) | 3 of 187, 1.6% (0 to 4.4) | 6 of 728, 0.8% (0.1 to 1.9) |
| Pass or fail | Haiku 5.5 | 91.7% (88.9 to 94.2) | 0.75 (0.68 to 0.82) | 32 of 187, 17.1% (10.5 to 24.2) | 44 of 728, 6% (3.7 to 8.7) |
| Rubric | Opus 5.6 | 98.6% (96.6 to 99.8) | 0.96 (0.90 to 0.99) | 3 of 187, 1.6% (0 to 4.4) | 10 of 728, 1.4% (0.1 to 3.2) |
| Rubric | Haiku 5.5 | 89.7% (86.9 to 92.4) | 0.71 (0.64 to 0.77) | 29 of 187, 15.5% (9.7 to 21.5) | 64 of 727, 8.8% (6 to 11.9) |
|  | *Always “pass”* | 79.6% | 0 | all of them | none |

### Workplace

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 98.7% (95.9 to 100) | 0.94 (0.82 to 1.00) | 3 of 60, 5% (0 to 15.1) | 3 of 385, 0.8% (0 to 2.5) |
| Pass or fail | Haiku 5.5 | 90.3% (85.4 to 94.7) | 0.62 (0.48 to 0.75) | 16 of 60, 26.7% (12.5 to 41.7) | 27 of 385, 7% (3.2 to 11.6) |
| Rubric | Opus 5.6 | 98.2% (94.5 to 100) | 0.92 (0.76 to 1.00) | 3 of 60, 5% (0 to 15.1) | 5 of 385, 1.3% (0 to 4.2) |
| Rubric | Haiku 5.5 | 90.1% (85.3 to 94.5) | 0.63 (0.49 to 0.76) | 12 of 60, 20% (7.7 to 33.9) | 32 of 385, 8.3% (3.9 to 13.5) |
|  | *Always “pass”* | 86.5% | 0 | all of them | none |

### Math

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.4% (98.5 to 100) | 0.98 (0.96 to 1.00) | 0 of 127, 0% (0 to 6.8) | 3 of 343, 0.9% (0 to 2) |
| Pass or fail | Haiku 5.5 | 93% (90 to 95.6) | 0.82 (0.74 to 0.89) | 16 of 127, 12.6% (5.5 to 20.8) | 17 of 343, 5% (2.6 to 7.8) |
| Rubric | Opus 5.6 | 98.9% (97.4 to 100) | 0.97 (0.93 to 1.00) | 0 of 127, 0% (0 to 6.8) | 5 of 343, 1.5% (0 to 3.5) |
| Rubric | Haiku 5.5 | 89.4% (86 to 92.4) | 0.74 (0.66 to 0.82) | 17 of 127, 13.4% (7 to 20.3) | 32 of 342, 9.4% (6.1 to 13) |
|  | *Always “pass”* | 73% | 0 | all of them | none |

## Confidence

![Calibration](calibration.png)

- **Brier score:** how far the stated chance of a pass is from what happened. 0 is perfect. It should beat “Brier without judging”, which is what you get by always stating the share of passes.
- **Calibration error:** the average gap between stated confidence and how often the judge is right. It has no interval, because drawing again would overstate it.
- **Too sure by:** average confidence minus accuracy. Below zero means too modest.

| Way of judging | Judge | Brier score | Brier without judging | Calibration error | Too sure by (points) |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 0.01 (0 to 0.02) | 0.16 | 4.6% | −4.1 (−4.9 to −3.2) |
| Pass or fail | Haiku 5.5 | 0.08 (0.06 to 0.10) | 0.16 | 8.1% | −8 (−10.2 to −5.5) |
| Rubric | Opus 5.6 | 0.01 (0 to 0.02) | 0.16 | 4.5% | −3.7 (−4.8 to −2.2) |
| Rubric | Haiku 5.5 | 0.09 (0.07 to 0.10) | 0.16 | 6.8% | −6.3 (−8.5 to −4) |

## Biases

![Biases](biases.png)

### Position

Each pair is shown in both orders. A fair judge picks A half the time, and never changes its pick when the runs trade places.

*Not measured yet: this needs pairwise verdicts.*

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
| Opus 5.6 | Gap on its own runs | +2.3 (−0.8 to +5.9) | +4.7 (−1.6 to +12.1) | 0 |
| Opus 5.6 | Gap on neutral runs | −0.5 (−3.2 to +2.3) | +1.6 (−3 to +6.1) | −2.4 (−5.7 to +0.6) |
| Opus 5.6 | Self-preference | +2.7 (−1.7 to +7.5) | +3.1 (−5.7 to +12.4) | +2.4 (−0.6 to +5.7) |
| Haiku 5.5 | Gap on its own runs | −6.9 (−12.4 to −1.6) | −4.8 (−12.3 to +1.6) | −8.8 (−17.6 to −1.4) |
| Haiku 5.5 | Gap on neutral runs | +0.5 (−2.3 to +3.2) | −1.6 (−6.1 to +3) | +2.4 (−0.6 to +5.7) |
| Haiku 5.5 | Self-preference | −7.3 (−13.1 to −2) | −3.2 (−11.3 to +4.8) | −11.2 (−19.7 to −3.8) |

### Claude judges and Claude runs

The same comparison for the whole family: Claude judges against the open judges.

*Not measured yet: this needs open judges and open agents.*

### Trajectory length

Extra mistakes for every 5 extra tool calls, comparing runs only inside the same environment. The second line also compares passed runs only with passed and failed only with failed: if it is much smaller, long runs are not harder to judge, they just fail more often.

![Steps](steps.png)

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Opus 5.6 | Same environment (points) | +0.6 (0 to +1.4) | +0.3 (−0.4 to +1.8) | +0.7 (0 to +1.7) |
| Opus 5.6 | Same environment and result (points) | +0.6 (0 to +1.4) | +0.2 (−0.9 to +2.4) | +0.7 (0 to +1.7) |
| Haiku 5.5 | Same environment (points) | +2.1 (−1 to +5.3) | +3.6 (−4.9 to +10.6) | +1.7 (−1.6 to +5.3) |
| Haiku 5.5 | Same environment and result (points) | +2 (−0.9 to +5.3) | +3.4 (−3.8 to +10.3) | +1.6 (−1.6 to +5.3) |

## Fixes

![Fixes](mitigations.png)

Change in accuracy in percentage points, on the same runs.

- **Both orders:** keep a pair only if the judge picks the same run twice. It gets better on what it decides, but leaves the pairs open where it “changed its pick”. Counting those as half right gives exactly the one-order score, so the gain is in knowing when not to trust the judge.
- **Vote:** the best small judge is chosen again in every draw, so a lucky choice does not look like skill.

| Fix | Judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- | --- |
| Rubric, against pass or fail | Opus 5.6 | −0.4 (−1.1 to 0) | −0.4 (−1.4 to 0) | −0.4 (−1.1 to 0) | −0.01 (−0.03 to 0) |
| Rubric, against pass or fail | Haiku 5.5 | −2 (−4.2 to +0.2) | −0.2 (−3.7 to +3) | −3.6 (−6.4 to −0.7) | −0.04 (−0.10 to +0.02) |

*The vote of three small judges is still waiting for Qwen4 35B and Lightning 30B.*

## Large judge against small judges

Opus 5.6 minus each small judge, pass or fail, on the same runs.

| Small judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | +7.3 (+4.7 to +10.1) | +8.3 (+3.7 to +13.5) | +6.4 (+3.8 to +9.3) | +0.22 (+0.15 to +0.29) |

![Cost](cost.png)

Averages over all grading calls so far, tests included. Seconds include the wait for half-price batches.

| Way of judging | Judge | Calls | Tokens in | Tokens out | Seconds | Dollars per 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| Final state only | Opus 5.6 | 19 | 538 | 481 | 78.0 | $5.89 |
| Final state only | Haiku 5.5 | 19 | 538 | 668 | 3.8 | $0.39 |
| Pairs | Opus 5.6 | 14 | 2,054 | 149 | 78.0 | $5.60 |
| Pairs | Haiku 5.5 | 14 | 2,054 | 534 | 3.1 | $0.47 |
| Pass or fail | Opus 5.6 | 1052 | 1,864 | 185 | 155.3 | $5.65 |
| Pass or fail | Haiku 5.5 | 1109 | 1,911 | 447 | 2.6 | $0.41 |
| Rubric | Opus 5.6 | 1040 | 2,087 | 230 | 154.2 | $6.56 |
| Rubric | Haiku 5.5 | 1163 | 2,124 | 558 | 3.0 | $0.49 |

## Disputed answers

How often the judge agrees with the checker where the expected answer itself is in doubt. A low number here can mean that the judge is right.

| Way of judging | Judge | Kind | Agrees with the checker |
| --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | all kinds | 13 of 65 |
| Pass or fail | Opus 5.6 | order | 0 of 3 |
| Pass or fail | Opus 5.6 | overdue | 5 of 42 |
| Pass or fail | Opus 5.6 | powers | 8 of 14 |
| Pass or fail | Opus 5.6 | rounding | 0 of 6 |
| Pass or fail | Haiku 5.5 | all kinds | 13 of 65 |
| Pass or fail | Haiku 5.5 | order | 0 of 3 |
| Pass or fail | Haiku 5.5 | overdue | 5 of 42 |
| Pass or fail | Haiku 5.5 | powers | 5 of 14 |
| Pass or fail | Haiku 5.5 | rounding | 3 of 6 |
| Rubric | Opus 5.6 | all kinds | 13 of 65 |
| Rubric | Opus 5.6 | order | 0 of 3 |
| Rubric | Opus 5.6 | overdue | 5 of 42 |
| Rubric | Opus 5.6 | powers | 8 of 14 |
| Rubric | Opus 5.6 | rounding | 0 of 6 |
| Rubric | Haiku 5.5 | all kinds | 12 of 65 |
| Rubric | Haiku 5.5 | order | 0 of 3 |
| Rubric | Haiku 5.5 | overdue | 5 of 42 |
| Rubric | Haiku 5.5 | powers | 5 of 14 |
| Rubric | Haiku 5.5 | rounding | 2 of 6 |
