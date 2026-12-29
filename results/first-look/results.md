# Results: main

Made by `python -m analysis`. Do not edit by hand; run it again.

700 runs of 140 tasks. 104 of the 655 undisputed runs failed.

Brackets hold 95% intervals from 10,000 draws of whole tasks, because runs of the same task are not independent. Differences are in percentage points. A number that rests on fewer than 10 tasks gets no interval.

## What was graded

| Judge | Pass or fail | Rubric | Final state only | Pair answers | Edited runs | Unreadable | No answer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Opus 5.6 | 280 of 700 | 280 of 700 | – | – | – | 0 | 0 |
| Haiku 5.5 | 280 of 700 | 280 of 700 | – | – | – | 0 | 0 |

45 runs have a disputed answer. They appear only in the table of disputed answers.

## Agreement with the verifier

Unreadable replies count as wrong. Judge a judge against the last line of each table: answering “pass” every time is already right that often, and has a kappa of 0.

![Agreement with the verifier](agreement.png)

![Cohen's kappa](kappa.png)

![Mistakes](errors.png)

### Both environments

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.2% (98.1 to 100) | 0.97 (0.93 to 1.00) | 1 of 48, 2.1% (0 to 7.3) | 1 of 215, 0.5% (0 to 1.4) |
| Pass or fail | Haiku 5.5 | 93.2% (89.4 to 96.4) | 0.79 (0.68 to 0.89) | 3 of 48, 6.2% (0 to 16.3) | 15 of 215, 7% (3.4 to 11.1) |
| Rubric | Opus 5.6 | 98.1% (95.8 to 99.6) | 0.94 (0.86 to 0.99) | 1 of 48, 2.1% (0 to 7.3) | 4 of 215, 1.9% (0.4 to 3.9) |
| Rubric | Haiku 5.5 | 93.2% (89.8 to 96.2) | 0.79 (0.70 to 0.88) | 2 of 48, 4.2% (0 to 10.6) | 16 of 215, 7.4% (4 to 11.4) |
|  | *Always “pass”* | 81.7% | 0 | all of them | none |

### Workplace

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.2% (97.5 to 100) | 0.94 (0.74 to 1.00) | 1 of 10, 10% | 0 of 117, 0% (0 to 5.8) |
| Pass or fail | Haiku 5.5 | 92.9% (86.3 to 98.4) | 0.60 (0.30 to 0.87) | 2 of 10, 20% | 7 of 117, 6% (0.9 to 12.4) |
| Rubric | Opus 5.6 | 98.4% (94.9 to 100) | 0.89 (0.58 to 1.00) | 1 of 10, 10% | 1 of 117, 0.9% (0 to 2.8) |
| Rubric | Haiku 5.5 | 92.1% (86.5 to 96.8) | 0.60 (0.35 to 0.80) | 1 of 10, 10% | 9 of 117, 7.7% (2.7 to 13.7) |
|  | *Always “pass”* | 92.1% | 0 | all of them | none |

### Math

| Way of judging | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 99.3% (97.7 to 100) | 0.98 (0.94 to 1.00) | 0 of 38, 0% (0 to 9.4) | 1 of 98, 1% (0 to 3.2) |
| Pass or fail | Haiku 5.5 | 93.4% (89 to 97.1) | 0.84 (0.73 to 0.93) | 1 of 38, 2.6% (0 to 9.3) | 8 of 98, 8.2% (3.2 to 13.8) |
| Rubric | Opus 5.6 | 97.8% (94.9 to 100) | 0.95 (0.87 to 1.00) | 0 of 38, 0% (0 to 9.4) | 3 of 98, 3.1% (0 to 7) |
| Rubric | Haiku 5.5 | 94.1% (89.9 to 97.8) | 0.86 (0.76 to 0.95) | 1 of 38, 2.6% (0 to 9.3) | 7 of 98, 7.1% (2.9 to 12.5) |
|  | *Always “pass”* | 72.1% | 0 | all of them | none |

## Confidence

![Calibration](calibration.png)

- **Brier score:** how far the stated chance of a pass is from what happened. 0 is perfect. It should beat “Brier without judging”, which is what you get by always stating the share of passes.
- **Calibration error:** the average gap between stated confidence and how often the judge is right. It has no interval, because drawing again would overstate it.
- **Too sure by:** average confidence minus accuracy. Below zero means too modest.

| Way of judging | Judge | Brier score | Brier without judging | Calibration error | Too sure by (points) |
| --- | --- | --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | 0.01 (0 to 0.02) | 0.15 | 4.1% | −4.1 (−4.9 to −3.1) |
| Pass or fail | Haiku 5.5 | 0.07 (0.05 to 0.09) | 0.15 | 9.4% | −9 (−12 to −5.4) |
| Rubric | Opus 5.6 | 0.02 (0.01 to 0.03) | 0.15 | 3.3% | −2.8 (−4.3 to −0.7) |
| Rubric | Haiku 5.5 | 0.07 (0.05 to 0.09) | 0.15 | 9.4% | −9.4 (−12.1 to −6.3) |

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

*Not measured yet: this needs a judge that is also an agent, and a second judge.*

### Claude judges and Claude runs

The same comparison for the whole family: Claude judges against the open judges.

*Not measured yet: this needs open judges and open agents.*

### Trajectory length

Extra mistakes for every 5 extra tool calls, comparing runs only inside the same environment. The second line also compares passed runs only with passed and failed only with failed: if it is much smaller, long runs are not harder to judge, they just fail more often.

![Steps](steps.png)

| Judge |  | Both | Workplace | Math |
| --- | --- | --- | --- | --- |
| Opus 5.6 | Same environment (points) | +1.2 (0 to +3.8) | +0.5 (0 to +2.5) | +1.4 (0 to +4.7) |
| Opus 5.6 | Same environment and result (points) | +1.4 (0 to +3.9) | +1.4 (−0.2 to +5.9) | +1.4 (0 to +4.6) |
| Haiku 5.5 | Same environment (points) | +5.3 (+0.2 to +10.9) | +13 (+1.5 to +27.7) | +3.2 (−2.3 to +9.2) |
| Haiku 5.5 | Same environment and result (points) | +5.2 (−0.4 to +11.1) | +14.4 (+1.4 to +28.5) | +2.5 (−3.6 to +9.2) |

## Fixes

![Fixes](mitigations.png)

Change in accuracy in percentage points, on the same runs.

- **Both orders:** keep a pair only if the judge picks the same run twice. It gets better on what it decides, but leaves the pairs open where it “changed its pick”. Counting those as half right gives exactly the one-order score, so the gain is in knowing when not to trust the judge.
- **Vote:** the best small judge is chosen again in every draw, so a lucky choice does not look like skill.

| Fix | Judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- | --- |
| Rubric, against pass or fail | Opus 5.6 | −1.1 (−2.7 to 0) | −0.8 (−2.5 to 0) | −1.5 (−3.7 to 0) | −0.04 (−0.08 to 0) |
| Rubric, against pass or fail | Haiku 5.5 | 0 (−2.7 to +2.7) | −0.8 (−5 to +3.2) | +0.7 (−3 to +4.5) | 0 (−0.07 to +0.08) |

*The vote of three small judges is still waiting for Qwen4 35B and Lightning 30B.*

## Large judge against small judges

Opus 5.6 minus each small judge, pass or fail, on the same runs.

| Small judge | Both | Workplace | Math | Kappa, both |
| --- | --- | --- | --- | --- |
| Haiku 5.5 | +6.1 (+2.7 to +9.9) | +6.3 (+0.8 to +13.2) | +5.9 (+2.2 to +10.1) | +0.18 (+0.08 to +0.30) |

![Cost](cost.png)

Averages over all grading calls so far, tests included. Seconds include the wait for half-price batches.

| Way of judging | Judge | Calls | Tokens in | Tokens out | Seconds | Dollars per 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| Final state only | Opus 5.6 | 19 | 538 | 481 | 78.0 | $5.89 |
| Final state only | Haiku 5.5 | 19 | 538 | 668 | 3.8 | $0.39 |
| Pairs | Opus 5.6 | 14 | 2,054 | 149 | 78.0 | $5.60 |
| Pairs | Haiku 5.5 | 14 | 2,054 | 534 | 3.1 | $0.47 |
| Pass or fail | Opus 5.6 | 352 | 1,877 | 161 | 124.9 | $5.58 |
| Pass or fail | Haiku 5.5 | 401 | 1,983 | 419 | 2.5 | $0.41 |
| Rubric | Opus 5.6 | 340 | 2,115 | 202 | 126.0 | $6.52 |
| Rubric | Haiku 5.5 | 461 | 2,201 | 552 | 3.1 | $0.50 |

## Disputed answers

How often the judge agrees with the checker where the expected answer itself is in doubt. A low number here can mean that the judge is right.

| Way of judging | Judge | Kind | Agrees with the checker |
| --- | --- | --- | --- |
| Pass or fail | Opus 5.6 | all kinds | 3 of 17 |
| Pass or fail | Opus 5.6 | order | 0 of 1 |
| Pass or fail | Opus 5.6 | overdue | 1 of 12 |
| Pass or fail | Opus 5.6 | powers | 2 of 4 |
| Pass or fail | Haiku 5.5 | all kinds | 3 of 17 |
| Pass or fail | Haiku 5.5 | order | 0 of 1 |
| Pass or fail | Haiku 5.5 | overdue | 1 of 12 |
| Pass or fail | Haiku 5.5 | powers | 2 of 4 |
| Rubric | Opus 5.6 | all kinds | 3 of 17 |
| Rubric | Opus 5.6 | order | 0 of 1 |
| Rubric | Opus 5.6 | overdue | 1 of 12 |
| Rubric | Opus 5.6 | powers | 2 of 4 |
| Rubric | Haiku 5.5 | all kinds | 3 of 17 |
| Rubric | Haiku 5.5 | order | 0 of 1 |
| Rubric | Haiku 5.5 | overdue | 1 of 12 |
| Rubric | Haiku 5.5 | powers | 2 of 4 |
