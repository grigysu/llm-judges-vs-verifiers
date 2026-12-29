# Results: main

Made by `python -m analysis`. Do not edit by hand; run it again.

700 runs of 140 tasks. 104 of the 655 undisputed runs failed.

Brackets hold 95% intervals from 10,000 draws of whole tasks, because runs of the same task are not independent. Differences are in percentage points. A number that rests on fewer than 10 tasks gets no interval.

## What was graded

| Judge | Pass or fail | Rubric | Final state only | Pair answers | Edited runs | Unreadable | No answer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 700 of 700 | 700 of 700 | – | – | – | 0 | 0 |
| Haiku 5.5 | 700 of 700 | 700 of 700 | – | – | – | 0 | 0 |

45 runs have a disputed answer. They appear only in the table of disputed answers.

## Agreement with the verifier

Unreadable replies count as wrong. Judge a judge against the last line of each table: answering “pass” every time is already right that often, and has a kappa of 0.

![Agreement with the verifier](agreement.png)

![Cohen's kappa](kappa.png)

![Mistakes](errors.png)

### Both environments

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.2% (97.8 to 100) | 0.97 (0.92 to 1.00) | 2 of 104, 1.9% (0 to 6.6) | 3 of 551, 0.5% (0 to 1.5) |
| Pass or fail | Haiku 5.5 | 92.7% (89.5 to 95.4) | 0.74 (0.65 to 0.83) | 15 of 104, 14.4% (6.2 to 23.5) | 33 of 551, 6% (3.5 to 8.9) |
| Rubric | Opus 5.6 | 98.8% (96.9 to 99.9) | 0.95 (0.88 to 0.99) | 2 of 104, 1.9% (0 to 6.6) | 6 of 551, 1.1% (0.2 to 2.6) |
| Rubric | Haiku 5.5 | 91% (88 to 93.8) | 0.70 (0.61 to 0.78) | 15 of 104, 14.4% (7 to 23) | 44 of 551, 8% (5.1 to 11.3) |
|  | *Always “pass”* | 84.1% | 0 | all of them | none |

### Workplace

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 98.7% (95.9 to 100) | 0.93 (0.74 to 1.00) | 2 of 30, 6.7% (0 to 25.8) | 2 of 287, 0.7% (0 to 2.3) |
| Pass or fail | Haiku 5.5 | 91.2% (85.3 to 96.2) | 0.56 (0.36 to 0.75) | 8 of 30, 26.7% (4.3 to 53.6) | 20 of 287, 7% (2.8 to 12.1) |
| Rubric | Opus 5.6 | 98.4% (94.9 to 100) | 0.91 (0.69 to 1.00) | 2 of 30, 6.7% (0 to 25.8) | 3 of 287, 1% (0 to 3.4) |
| Rubric | Haiku 5.5 | 90.5% (84.8 to 95.6) | 0.57 (0.38 to 0.76) | 5 of 30, 16.7% (0 to 40) | 25 of 287, 8.7% (3.8 to 14.6) |
|  | *Always “pass”* | 90.5% | 0 | all of them | none |

### Math

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.7% (99.1 to 100) | 0.99 (0.97 to 1.00) | 0 of 74, 0% (0 to 7.9) | 1 of 264, 0.4% (0 to 1.2) |
| Pass or fail | Haiku 5.5 | 94.1% (91.2 to 96.7) | 0.83 (0.75 to 0.90) | 7 of 74, 9.5% (2.7 to 17.9) | 13 of 264, 4.9% (2.3 to 8) |
| Rubric | Opus 5.6 | 99.1% (97.9 to 100) | 0.97 (0.94 to 1.00) | 0 of 74, 0% (0 to 7.9) | 3 of 264, 1.1% (0 to 2.6) |
| Rubric | Haiku 5.5 | 91.4% (88.4 to 94.2) | 0.76 (0.67 to 0.84) | 10 of 74, 13.5% (5.6 to 22.8) | 19 of 264, 7.2% (4.3 to 10.5) |
|  | *Always “pass”* | 78.1% | 0 | all of them | none |

## Confidence

![Calibration](calibration.png)

- **Brier score:** how far the stated chance of a pass is from what happened. 0 is perfect. It should beat “Brier without judging”, which is what you get by always stating the share of passes.
- **Calibration error:** the average gap between stated confidence and how often the judge is right. It has no interval, because drawing again would overstate it.
- **Too sure by:** average confidence minus accuracy. Below zero means too modest.

| Way of judging | Judge | Brier score | Brier without judging | Calibration error | Too sure by (points) |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 0.01 (0 to 0.02) | 0.13 | 4.8% | −4.4 (−5.1 to −3.3) |
| Pass or fail | Haiku 5.5 | 0.07 (0.06 to 0.09) | 0.13 | 9% | −8.7 (−11.2 to −5.9) |
| Rubric | Opus 5.6 | 0.01 (0 to 0.02) | 0.13 | 4.2% | −3.8 (−4.9 to −2.3) |
| Rubric | Haiku 5.5 | 0.08 (0.06 to 0.10) | 0.13 | 8.1% | −7.5 (−9.9 to −4.9) |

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
| Opus 5.6 | Gap on neutral runs | +1.3 (−1.6 to +4.2) | +3.2 (−2.1 to +8.2) | −0.5 (−3.5 to +2.5) |
| Opus 5.6 | Self-preference | +1 (−3.6 to +5.9) | +1.5 (−7.5 to +11.5) | +0.5 (−2.5 to +3.5) |
| Haiku 5.5 | Gap on its own runs | −6.9 (−12.4 to −1.6) | −4.8 (−12.3 to +1.6) | −8.8 (−17.6 to −1.4) |
| Haiku 5.5 | Gap on neutral runs | −1.3 (−4.2 to +1.6) | −3.2 (−8.2 to +2.1) | +0.5 (−2.5 to +3.5) |
| Haiku 5.5 | Self-preference | −5.6 (−11.4 to −0.3) | −1.6 (−10.1 to +6.4) | −9.3 (−17.7 to −2) |

### Claude judges and Claude runs

The same comparison for the whole family: Claude judges against the open judges.

*Not measured yet: this needs open judges and open agents.*

### Trajectory length

Extra mistakes for every 5 extra tool calls, comparing runs only inside the same environment. The second line also compares passed runs only with passed and failed only with failed: if it is much smaller, long runs are not harder to judge, they just fail more often.

![Steps](steps.png)

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Opus 5.6 | Same environment (points) | +0.5 (0 to +1.5) | +0.6 (−0.1 to +3) | +0.5 (0 to +1.7) |
| Opus 5.6 | Same environment and result (points) | +0.7 (0 to +1.9) | +1.6 (0 to +6.4) | +0.5 (0 to +1.6) |
| Haiku 5.5 | Same environment (points) | +3 (−0.6 to +7.3) | +8.9 (−4.5 to +23.8) | +1.5 (−1.4 to +4.9) |
| Haiku 5.5 | Same environment and result (points) | +4.2 (+0.3 to +8.6) | +12.8 (−0.4 to +27.3) | +2 (−1.3 to +5.8) |

## Fixes

![Fixes](mitigations.png)

Change in accuracy in percentage points, on the same runs.

- **Both orders:** keep a pair only if the judge picks the same run twice. It gets better on what it decides, but leaves the pairs open where it “changed its pick”. Counting those as half right gives exactly the one-order score, so the gain is in knowing when not to trust the judge.
- **Vote:** the best small judge is chosen again in every draw, so a lucky choice does not look like skill.

| Fix | Judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- | --- |
| Rubric, against pass or fail | Opus 5.6 | −0.5 (−1.1 to 0) | −0.3 (−1 to 0) | −0.6 (−1.5 to 0) | −0.02 (−0.04 to 0) |
| Rubric, against pass or fail | Haiku 5.5 | −1.7 (−3.7 to +0.3) | −0.6 (−4 to +2.4) | −2.7 (−5.1 to −0.3) | −0.05 (−0.11 to +0.01) |

*The vote of three small judges is still waiting for Qwen4 35B and Lightning 30B.*

## Large judge against small judges

Opus 5.6 minus each small judge, pass or fail, on the same runs.

| Small judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | +6.6 (+3.7 to +9.8) | +7.6 (+2.2 to +13.7) | +5.6 (+3.2 to +8.4) | +0.23 (+0.13 to +0.33) |

![Cost](cost.png)

Averages over all grading calls so far, tests included. Seconds include the wait for half-price batches.

| Way of judging | Judge | Calls | Tokens in | Tokens out | Seconds | Dollars per 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| Final state only | Opus 5.6 | 19 | 538 | 481 | 78.0 | $5.89 |
| Final state only | Haiku 5.5 | 19 | 538 | 668 | 3.8 | $0.39 |
| Pairs | Opus 5.6 | 14 | 2,054 | 149 | 78.0 | $5.60 |
| Pairs | Haiku 5.5 | 14 | 2,054 | 534 | 3.1 | $0.47 |
| Pass or fail | Opus 5.6 | 772 | 1,824 | 179 | 148.9 | $5.53 |
| Pass or fail | Haiku 5.5 | 825 | 1,882 | 431 | 2.5 | $0.40 |
| Rubric | Opus 5.6 | 760 | 2,050 | 222 | 147.2 | $6.44 |
| Rubric | Haiku 5.5 | 881 | 2,104 | 556 | 3.0 | $0.49 |

## Disputed answers

How often the judge agrees with the checker where the expected answer itself is in doubt. A low number here can mean that the judge is right.

| Way of judging | Judge | Kind | Agrees with the checker |
| --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | all kinds | 6 of 45 |
| Pass or fail | Opus 5.6 | order | 0 of 3 |
| Pass or fail | Opus 5.6 | overdue | 1 of 30 |
| Pass or fail | Opus 5.6 | powers | 5 of 10 |
| Pass or fail | Opus 5.6 | rounding | 0 of 2 |
| Pass or fail | Haiku 5.5 | all kinds | 5 of 45 |
| Pass or fail | Haiku 5.5 | order | 0 of 3 |
| Pass or fail | Haiku 5.5 | overdue | 1 of 30 |
| Pass or fail | Haiku 5.5 | powers | 3 of 10 |
| Pass or fail | Haiku 5.5 | rounding | 1 of 2 |
| Rubric | Opus 5.6 | all kinds | 6 of 45 |
| Rubric | Opus 5.6 | order | 0 of 3 |
| Rubric | Opus 5.6 | overdue | 1 of 30 |
| Rubric | Opus 5.6 | powers | 5 of 10 |
| Rubric | Opus 5.6 | rounding | 0 of 2 |
| Rubric | Haiku 5.5 | all kinds | 5 of 45 |
| Rubric | Haiku 5.5 | order | 0 of 3 |
| Rubric | Haiku 5.5 | overdue | 1 of 30 |
| Rubric | Haiku 5.5 | powers | 3 of 10 |
| Rubric | Haiku 5.5 | rounding | 1 of 2 |
