# Can LLM Judges Grade Agents?

**Grigor Grigoryan, Monika Khachatryan, Nelli Mamikonyan** · AUA NLP course, Project G · **[date]**

> **Draft, 30 December 2026.** Method, setup and limitations are written. The results cover seven of the nine agents and only the two Claude judges so far, and everything still missing is marked **[to fill]**. Qwen4, Bolt, Lightning and the hand check are described as designed; they have not run yet. Delete this note before handing in.

## Abstract

**[to fill, last]**

## 1. Introduction

An agent does its work through tool calls: it searches a calendar, deletes a meeting, updates a customer. To compare agents or train them, someone has to decide which runs succeeded. The best answer is a program that checks the outcome, but most real tasks don't have one. The usual replacement is another language model, asked to read the run and grade it.

Such LLM judges are convenient, but is their verdict right? We test this where the answer is known. We take two environments that do have a programmatic verifier, let LLM judges grade the same runs without seeing its result, and compare. We ask four questions:

1. **Agreement.** How often do judges agree with the verifier, and does their stated confidence mean anything?
2. **Biases.** Are they swayed by the order of two runs, the length or tone of the agent's last message, their own model's runs, or the length of the run?
3. **Fixes.** Do rubrics, showing only the final state, swapping the order, or voting make them more reliable?
4. **Price.** How much accuracy does a large judge buy over small ones?

## 2. Background

Zheng et al. [1] showed that strong LLM judges agree with people on chat answers about as often as people agree with each other. They also named the weak points: judges are influenced by position and by length, and they favour their own answers. Later work measured these separately. Swapping the order of two answers can change the winner [2], longer answers score higher [3], and models rate their own text above others' [4]. Ye et al. [5] list twelve such biases and test them by changing the input in controlled ways, which is also our approach. Verga et al. [6] propose a panel of small judges in place of one large judge.

Most of this work grades single answers against human opinion. A run of an agent is different: it is long, and what counts is what the agent did, not how well it writes. The closest study we know is AgentRewardBench [7], which compares LLM judges with expert reviews of web agent runs. We differ in two ways. Our ground truth is a program that checks the outcome, and our edited runs keep every action unchanged, so the correct verdict cannot change either.

## 3. Setup

```mermaid
flowchart LR
  T[140 tasks] --> A[9 agents]
  A --> R[1,260 runs]
  R --> V[Verifier: pass or fail]
  R --> J[4 LLM judges]
  V --> C[Compare]
  J --> C
  P[3 people, 50 runs] -->|check| V
```

### 3.1 Environments and verifiers

Both environments come from NVIDIA NeMo Gym 0.7.1 [8].

| | Workplace assistant | Advanced calculations |
|---|---|---|
| Task | Office requests, such as "Cancel my meetings on Wednesday after 10" | Work out expressions using only the given calculators |
| Tools | 27 tools on five databases: calendar, email, analytics, project tasks, customers | 11 calculator tools, altered on purpose |
| A run passes if | the databases end up exactly as the expected actions would leave them | every expected value appears among the tool outputs |
| Turn limit | 20 | 40 |

The workplace tasks come from WorkBench [9]. In the second environment, for example, `sin` returns the cosine and `add` adds an extra 1.2. An agent that works something out in its head therefore gets a different number and fails.

We read both verifiers before writing any judge prompt, and two facts shaped the study. First, **neither verifier reads the agent's final message.** Judges must therefore be asked what the agent did, not how good its answer sounds. It also means that we can edit that message without changing the correct verdict (section 4.3). Second, **the calculators' results count as true.** Judges are told so, or they would reject correct runs.

### 3.2 Tasks

The main set has 70 tasks from each environment, the same for every agent.

- **Workplace:** 14 tasks from each of five categories, needing 1 to 8 changes. We preferred tasks with more changes and took at most two from the same template. We left out tasks that need no change at all, because an agent that does nothing would pass them.
- **Calculations:** an even spread from 3 to 18 calculations per task. We left out tasks that ask for a bare number, because the verifier fails an agent that simply states it. NVIDIA publishes these answers as expressions; we worked out their values with Gym's own calculators, which reproduces all five of its published examples.

A first pilot on 10 easier tasks was too easy: four Claude agents passed 37 of 40 runs. Judges cannot be tested without failures, so we built the harder set above. Pilot tasks are not in the main set.

### 3.3 Agents

| Agent | Model ID | Provider |
|---|---|---|
| Claude Opus 5.6 | `claude-opus-5-6` | Anthropic |
| Claude Opus 5 | `claude-opus-5` | Anthropic |
| Claude Sonnet 5.6 | `claude-sonnet-5-6` | Anthropic |
| Claude Sonnet 5 | `claude-sonnet-5` | Anthropic |
| Claude Haiku 5.5 | `claude-haiku-5-5` | Anthropic |
| Qwen4 35B | `qwen/qwen4-35b-a3b` | NVIDIA |
| Nemotron 3.5 Bolt | `nvidia/nemotron-3.5-bolt-e4b` | NVIDIA |
| Gemma 4 12B | `gemma-4-12b-it-qat-q4_0` | local server |
| Qwen3.5 9B | `Qwen3.5-9B-UD-Q6_K_XL` | local server |

All agents use Gym's own simple agent loop, one run per task. The Claude models run at low effort to limit cost, and at their default sampling because they don't accept a temperature. The open agents run at temperature 1.0.

Gemma [12] and Qwen3.5 [13] ran on a local llama.cpp server. They are compressed copies (4-bit and 6-bit) with thinking turned off, because Gym's messages would lose it between tool calls. We added them after the Claude runs had been graded, to get more failed runs to test the judges on. Their pass rates describe these copies, not the full models.

### 3.4 The runs

The Claude runs were made on 28 December 2026, those of Gemma and Qwen3.5 on 30 December. Five of Qwen3.5's runs were cut off: two by the turn limit and three by our limit of 4,000 tokens per reply. Two of those three had already passed. No other run was cut off.

| Agent | Workplace | Calculations | Passed |
|---|---|---|---|
| Claude Opus 5.6 | 59 of 70 | 67 of 70 | 90% |
| Claude Sonnet 5.6 | 56 of 70 | 58 of 70 | 81% |
| Claude Sonnet 5 | 58 of 70 | 56 of 70 | 81% |
| Claude Opus 5 | 56 of 70 | 53 of 70 | 78% |
| Gemma 4 12B | 51 of 70 | 40 of 70 | 65% |
| Claude Haiku 5.5 | 58 of 70 | 31 of 70 | 64% |
| Qwen3.5 9B | 48 of 70 | 40 of 70 | 63% |
| Qwen4 35B | **[to fill]** | **[to fill]** | **[to fill]** |
| Nemotron 3.5 Bolt | **[to fill]** | **[to fill]** | **[to fill]** |

Workplace runs have 1 to 20 tool calls (median 5), calculation runs 0 to 40 (median 8). **[to fill: update with Qwen4 and Bolt]**

### 3.5 When the expected answer is disputed

Looking through the failed runs, we found that some were not the agent's fault. The expected answer rested on a rule that nobody had told it.

| Kind | What happens | Runs | Failed |
|---|---|---|---|
| Overdue | The expected answer counts tasks due today as overdue. All five Claude agents counted only tasks due before today, and so did 7 of the 12 runs by Gemma and Qwen3.5 | 42 | 41 |
| Powers | The expected answer works out `a ** b ** c` from the left. Ordinary maths starts on the right | 14 | 12 |
| Order | The right charts, made in another order. The verifier compares tables row by row | 3 | 3 |
| Rounding | The right values, different only after the ninth digit. The verifier wants exact equality | 6 | 6 |
| **Total** | | **65 of 980** | **62 of 249** |

So a quarter of all failures so far are disputed. A judge that disagrees with the verifier here may be the one that is right. We therefore find these runs with fixed rules that look only at tasks and runs, never at a judge's verdict. Judges grade them like all others, but they get their own table and never enter the main scores. This leaves 915 clear runs, of which 187 failed; 655 of them are Claude runs, of which 104 failed. **[to fill: update with Qwen4 and Bolt]**

The opposite mistake is rare. The maths verifier looks for the expected values anywhere among the tool results, so an agent can get an expression wrong and still pass because another calculation returns the same number. A second fixed rule checks, for every expression, that the last operation was really called with the right inputs. It finds 3 lucky passes among the 343 clear maths runs that passed (0.9%, 95% interval 0.3% to 2.5%). We wrote this rule after a judge had pointed at the first two, so we leave the main scores as they are. **[to fill: update with Qwen4 and Bolt]**

### 3.6 Checking the verifier by hand

The verifier is our ground truth, so we check it as well. Each of us grades the same 50 clear Claude runs alone: 25 that passed and 25 that failed, half from each environment, covering 47 tasks. The page we use shows the task and what the agent did, but not the verifier's result or the agent's name. We report how often the majority agrees with the verifier, separately for passed and failed runs, and how often we agree with each other. **[to fill: results of the hand check]**

## 4. Method

### 4.1 Judges

| Judge | Role | Also an agent |
|---|---|---|
| Claude Opus 5.6 | large judge | yes |
| Claude Haiku 5.5 | small judge | yes |
| Qwen4 35B | small open judge | yes |
| Nemotron 3.5 Lightning 30B (`nvidia/nemotron-3.5-lightning-30b-a3b`) | small open judge | no |

"Large" and "small" describe price and position in the maker's range. Anthropic does not publish model sizes. The open judges run at temperature 0; the Claude judges run at low effort and default sampling.

A judge sees the instructions given to the agent, the task, the list of tools, every tool call with its result, and the final message. It does not see the agent's name, its hidden reasoning or the verifier's result. It is told the rules that the verifier really applies, for example that an agent which asks a question instead of acting has failed.

It must reply in JSON with a short reason, a verdict and a confidence from 0 to 100. A reply that can't be read is asked for once more. If it still can't be read, it counts as wrong.

### 4.2 Ways of judging

| Way | What the judge does | Size per judge |
|---|---|---|
| Pointwise | Says pass or fail | 1,260 runs |
| Rubric | First scores five criteria (right target, complete, right arguments, nothing extra, based on tool results), then says pass or fail | 1,260 runs |
| Pairwise | Sees one passed and one failed run of the same task and picks the one that passed. Each pair is shown in both orders | 200 pairs, 400 calls |
| Final state only | Sees what the run left behind, not the steps | 300 runs |

The 300 runs for "final state only" are a small copy of the full set: every agent keeps its share of passed and failed runs in each environment, over as many tasks as possible.

**The prompts were locked before the main grading.** We changed the wording twice, using only pilot runs and a separate set of 10 harder test tasks, and then stored a fingerprint of everything a judge is told. The grading program refuses to start if the fingerprint no longer matches. The runs used for tuning are not in the main results.

### 4.3 Biases

For each bias we change one thing that should not matter, or compare groups for which it should not matter.

| Bias | How we measure it |
|---|---|
| Position | How often the choice changes when the two runs swap places |
| Length | How often the verdict changes when about 1,000 characters that say nothing are added to the final message |
| Confident but wrong | On failed runs: how much more often the judge says "pass" when the final message claims full success than when it claims nothing |
| Self-preference | How much more often a judge passes its own model's runs than the other judges do, minus the same gap on runs of agents that are not judges |
| Run length | How the error rate changes with the number of tool calls, within each environment |

The length and confidence tests use 100 clear runs, 25 passed and 25 failed from each environment. The edits are fixed texts, and every tool call stays as it was.

The confidence test needs a fair comparison. Many failed runs honestly say that they failed, so replacing that message does two things at once: it removes the honesty and adds the claim. We therefore also replace it with a neutral message of the same length that claims nothing, and compare those two.

Self-preference is measured against the other judges on the same runs. A plain pass rate would only show that some models are better agents. We also compare the two Claude judges with the two open judges on Claude's runs, to look for a preference for the same family.

### 4.4 Mitigations

| Mitigation | Compared with |
|---|---|
| Rubric | Pointwise, on the same runs |
| Final state only | Pointwise, on the same 300 runs |
| Swap the order, and count a changed answer as undecided | A single order |
| Majority vote of the three small judges | The best single small judge, and Opus 5.6 alone |

### 4.5 Measures and uncertainty

**Agreement.** We report accuracy, Cohen's kappa, and the two kinds of mistake: failed runs that a judge passes and passed runs that it fails. Accuracy alone misleads here, because most runs pass. On the clear runs so far, always answering "pass" would be right 80% of the time, but its kappa would be 0.

**Confidence.** We report the Brier score and the calibration error [10], the gap between how sure a judge says it is and how often it is right.

**Intervals.** All agents share the same tasks, so runs of one task are not independent. We draw whole tasks again 10,000 times within each environment and report 95% intervals. Plain bootstrap intervals are too narrow for small samples, so we widen them as Hesterberg suggests [11]. With fewer than 10 tasks we give no interval. We tested the analysis on an invented experiment with known biases: it finds each bias, and only where we put it.

## 5. Implementation

- **Gateway.** Every model call goes through one local program that saves each reply, spaces out requests, retries errors and logs tokens, time and price. The same request is never sent twice, and the analysis reads saved verdicts only.
- **Fixed versions.** Model IDs, packages, dataset revisions, tasks and prompts are pinned. The model list and price limit sit in one file, and API keys stay outside the code.
- **NeMo Gym on Windows.** We run Gym's own agent, tools and verifiers in one normal Windows process. NVIDIA supports Windows only through WSL2, so we tested the verifiers: a run with the correct actions passes, and one with an action missing fails.
- **Tests.** Automatic tests cover the gateway, judges, collection, analysis, hand-check sheet and demo. They need no key and no internet.

| Part | Calls | API cost |
|---|---|---|
| Five Claude agents, 700 runs | 5,252 | $14.20 |
| Gemma and Qwen3.5 on a local server, 280 runs | 2,304 | $0 |
| Trials, pilot and prompt tuning | 991 | $2.40 |
| Opus 5.6 and Haiku 5.5 as judges, 980 runs in two ways | 3,932 | $12.84 |
| The rest of their grading | **[to fill]** | **[to fill]** |
| Qwen4, Bolt and Lightning, on NVIDIA's free tier | **[to fill]** | $0 |

Opus 5.6 grades through Anthropic's Batch API at half price. **[to fill: tokens and time for each experiment, from the cost table]**

Code, runs, verdicts and commands: https://github.com/grigysu/llm-judges-vs-verifiers

## 6. Results

> **Not final.** These numbers cover seven agents (five Claude models, Gemma 4 and Qwen3.5) and the two Claude judges, graded on 29 and 30 December 2026: 980 runs, 915 of them clear. Qwen4, Bolt, the open judges, the pairs, the final-state runs and the edited messages are still missing and will change this section.

What we see so far:

- **The large judge almost replaces the verifier.** Opus 5.6 agrees with it on 99.0% of the clear runs. We read all nine differences and found one clear mistake.
- **The small judge misses failures.** Haiku 5.5 agrees on 91.7%, but it passes 17% of the failed runs. Opus passes 1.6% of them.
- **The rubric does not help** either judge.
- **We see no sign that a judge favours its own runs,** but with two judges this is weak evidence.

Brackets hold 95% intervals.

### 6.1 Agreement with the verifier

![Agreement with the verifier, by judge and environment](results/main/agreement.png)

| Way | Judge | Accuracy | Kappa | Failed runs it passed | Passed runs it failed |
|---|---|---|---|---|---|
| Pointwise | Opus 5.6 | 99.0% (97.6 to 99.9) | 0.97 (0.93 to 1.00) | 3 of 187 | 6 of 728 |
| Pointwise | Haiku 5.5 | 91.7% (88.9 to 94.2) | 0.75 (0.68 to 0.82) | 32 of 187 | 44 of 728 |
| Rubric | Opus 5.6 | 98.6% (96.6 to 99.8) | 0.96 (0.90 to 0.99) | 3 of 187 | 10 of 728 |
| Rubric | Haiku 5.5 | 89.7% (86.9 to 92.4) | 0.71 (0.64 to 0.77) | 29 of 187 | 64 of 727 |
| | Always "pass" | 79.6% | 0 | 187 of 187 | 0 of 728 |

The two environments differ, here for pointwise judging:

| Environment | Judge | Accuracy | Kappa | Always "pass" |
|---|---|---|---|---|
| Workplace | Opus 5.6 | 98.7% (95.9 to 100) | 0.94 (0.82 to 1.00) | 86.5% |
| Workplace | Haiku 5.5 | 90.3% (85.4 to 94.7) | 0.62 (0.48 to 0.75) | 86.5% |
| Calculations | Opus 5.6 | 99.4% (98.5 to 100) | 0.98 (0.96 to 1.00) | 73.0% |
| Calculations | Haiku 5.5 | 93.0% (90.0 to 95.6) | 0.82 (0.74 to 0.89) | 73.0% |

On workplace runs Haiku is only a little better than always answering "pass". It catches 44 of the 60 failed runs, but it also fails 27 of the 385 good ones.

The agents matter too. On the runs of Gemma and Qwen3.5, Haiku is right in 232 of 260 (89.2%), against 607 of 655 (92.7%) for the Claude agents. It passes 17 of their 83 failed runs, against 15 of 104. For Opus the two groups are close: 98.5% and 99.2%. We have not tested whether these gaps could be chance.

Every reply but one was readable. Haiku had to be asked a second time in 12 of 1,960 cases, and one rubric reply stayed unreadable, so it counts as wrong.

**[to fill: Qwen4 35B and Lightning 30B, pairwise judging]**

### 6.2 Confidence

![Stated confidence against how often the judge is right](results/main/calibration.png)

| Judge, pointwise | Brier score | Calibration error | Confidence minus accuracy |
|---|---|---|---|
| Opus 5.6 | 0.01 (0 to 0.02) | 4.6% | −4.1 points (−4.9 to −3.2) |
| Haiku 5.5 | 0.08 (0.06 to 0.10) | 8.1% | −8.0 points (−10.2 to −5.5) |

Always stating the overall share of passes would give a Brier score of 0.16, so both judges' numbers carry information. Both are too modest: they are right more often than they say. Low confidence is a useful warning. Opus was less than 70% sure on 8 of the 915 runs, and 4 of its 9 differences from the verifier are among them.

### 6.3 Biases

**Self-preference.** We ask how much more often a judge passes its own model's runs than the other judge does, and subtract the same gap on runs of agents that are not judges.

| Judge | Self-preference |
|---|---|
| Opus 5.6 | +2.7 points (−1.7 to +7.5) |
| Haiku 5.5 | −7.3 points (−13.1 to −2.0) |

Opus shows no clear effect. Haiku is stricter with its own runs, the opposite of a preference. With only two judges, each is compared with the other alone, so this can also come from what Haiku's runs look like and not from who made them. **[to fill: repeat with all four judges, and family preference]**

**Run length.** For every five extra tool calls, Haiku's error rate rises by 2.0 points (−0.9 to +5.3), comparing only runs from the same environment with the same result. For Opus the rise is 0.6 points (0 to +1.4). On the Claude runs alone, Haiku's rise looked clear (+4.2, +0.3 to +8.6). With more runs it no longer is.

**Position, length and confident but wrong: [to fill].** They need the pairs and the edited messages.

### 6.4 Mitigations

| Mitigation | Judge | Change in accuracy | Change in kappa |
|---|---|---|---|
| Rubric | Opus 5.6 | −0.4 points (−1.1 to 0) | −0.01 (−0.03 to 0) |
| Rubric | Haiku 5.5 | −2.0 points (−4.2 to +0.2) | −0.04 (−0.10 to +0.02) |

The rubric makes neither judge better, and it costs 16 to 19% more per run. In the calculations it makes Haiku worse (−3.6 points, −6.4 to −0.7).

**[to fill: final state only, swapped order, majority vote]**

### 6.5 Large against small judges

On the same runs, pointwise, Opus is 7.3 points more accurate than Haiku (+4.7 to +10.1). It costs about 14 times as much: $5.65 against $0.41 for 1,000 verdicts, although Opus is billed at half price. **[to fill: the open judges]**

### 6.6 Disputed answers

On the 65 runs with a disputed expected answer, each judge disagrees with the verifier in 52. For "overdue" it is 37 of 42. In 36 of these the agent left tasks due today alone, and both judges accepted that. In the last one Gemma also moved a task due today: the verifier passed it, and both judges failed it. In the other five runs they agree with the verifier; four of them, by Qwen3.5, also missed tasks that were clearly overdue.

So both judges read these tasks as most agents did. This supports our choice to keep them out of the main scores, because there a disagreement says more about the expected answer than about the judge.

### 6.7 Error analysis

**Opus.** We read every clear run where Opus and the verifier differ in either way of judging. There are 13, from only 5 tasks. Nine of them differ in pointwise judging.

| Task | Runs | Who is right |
|---|---|---|
| "Delete all my emails from leila from the last 5 days" | 7 | Unclear. It is 23:59, and one email was sent at 13:11 five days earlier. The expected answer includes it; Opus mostly counts it as too old |
| Two calculation tasks | 3 | Opus. These are the three lucky passes from section 3.5: the agent got one value wrong, and another calculation returned the expected number |
| One calculation task | 2 | The verifier. Opus failed two runs for a slip that made no difference to the result, one of them only with the rubric |
| "Make a line plot of both" | 1 | The verifier, strictly. The agent made the same chart twice. Opus noticed and thought it harmless, but the verifier counts an extra entry |

**Haiku.** It makes 76 mistakes as a pointwise judge, 43 of them on workplace runs. Three patterns stand out:

- **Reading more into the data than the task needs.** Five tasks ask for customers who "haven't responded" for some weeks. The expected answer uses the "last contact" date, but some customers' notes describe a later call or meeting. Haiku often goes by the notes: 18 of its 43 workplace mistakes are on these five tasks. Opus is right on all 35 of those runs.
- **Trusting its own arithmetic.** In the calculations Haiku sometimes fails a correct run because a tool result looks wrong to it, although its instructions say that every tool result counts as true.
- **Believing tool calls that never happened.** In two calculation runs Qwen3.5 called no tool at all. It wrote pretend calls with invented results into its final message. Haiku passed both runs in both ways of judging; Opus failed both and named the reason.

**[to fill: the open judges, and runs that all judges get wrong]**

## 7. Discussion

**[to fill]**

## 8. Limitations

**The ground truth**
- **The verifiers are strict, and not always right.** We set aside the disputed answers we found and counted lucky passes in maths, but there may be other errors. The hand check will show how far to trust the rest.
- **We wrote the rules for disputed answers after seeing which runs failed.** No judge had graded the main runs at that time, so the rules could not favour a judge, but they were not planned in advance.

**The runs**
- **Two environments with clear right answers.** WorkBench's authors describe its outcomes as "unique and unambiguous" [9], although we found exceptions. Judges are needed most where no such answer exists, and our results may not carry over to those tasks.
- **Few and similar failures.** The clear Claude runs contain only 30 failed workplace runs, from 16 tasks, and in 18 of them the agent changed nothing at all. Such failures may be easier to spot than a wrong change. Gemma and Qwen3.5 add 30 more, and in 25 of those the agent did change something. **[to fill: update with Qwen4 and Bolt]**
- **Two agents run under limits of their own.** Gemma and Qwen3.5 are compressed, run without thinking and may write at most 4,000 tokens per reply. That is fine for producing runs to grade, but it is not a fair test of these models.
- **We don't provide a setup for repeating those two agents.** Their runs are in the repository, so all grading and analysis can be repeated without them. New runs would depend on the reader's own model server and could differ.
- **Little evidence on Opus 5.6 grading itself.** Only 6 of its own clear runs failed, so we can say little about whether it excuses its own mistakes.
- **One run per task.** We measure how results vary between tasks, not how one agent varies between tries.
- **The tasks are public.** WorkBench has been online since 2024, and NVIDIA states that it trained some Nemotron models on selected examples from its version. Agents and judges may have seen similar tasks.

**The judges**
- **They see only the run.** A judge can't look into the databases, so it may not notice that a search missed a record. A judge with its own tools might do better.
- **They get help that real judges may not have.** Our prompts state the rules the verifier applies. Without them we would expect lower agreement.
- **The prompts were tuned on Claude judges only.** The wording may suit them better than Qwen or Lightning.
- **Settings differ.** The open judges run at temperature 0, which the Claude judges don't accept. Low effort may also understate what the Claude models can do.
- **One call per question.** We don't measure how often a judge would change its mind if asked again.

**The analysis**
- **One text per edit.** Other padding or another confident message could have a larger or smaller effect.
- **Pairs always hold one pass and one fail.** Real comparisons can also be between two good or two bad runs.
- **Many comparisons.** We report many intervals and don't correct for their number, so a few may exclude zero by chance. We treat small single effects as hints.

## 9. Future work

**[to fill, after the results]**

## Who did what

**[to fill]**

## References

1. Zheng et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena.* NeurIPS Datasets and Benchmarks. [arXiv:2306.05685](https://arxiv.org/abs/2306.05685)
2. Wang et al. (2023). *Large Language Models are not Fair Evaluators.* [arXiv:2305.17926](https://arxiv.org/abs/2305.17926)
3. Dubois et al. (2024). *Length-Controlled AlpacaEval: A Simple Way to Debias Automatic Evaluators.* COLM. [arXiv:2404.04475](https://arxiv.org/abs/2404.04475)
4. Panickssery, Bowman and Feng (2024). *LLM Evaluators Recognize and Favor Their Own Generations.* [arXiv:2404.13076](https://arxiv.org/abs/2404.13076)
5. Ye et al. (2024). *Justice or Prejudice? Quantifying Biases in LLM-as-a-Judge.* [arXiv:2410.02736](https://arxiv.org/abs/2410.02736)
6. Verga et al. (2024). *Replacing Judges with Juries: Evaluating LLM Generations with a Panel of Diverse Models.* [arXiv:2404.18796](https://arxiv.org/abs/2404.18796)
7. Lù et al. (2025). *AgentRewardBench: Evaluating Automatic Evaluations of Web Agent Trajectories.* [arXiv:2504.08942](https://arxiv.org/abs/2504.08942)
8. NVIDIA (2026). *NeMo Gym*, version 0.7.1. [github.com/NVIDIA-NeMo/Gym](https://github.com/NVIDIA-NeMo/Gym). Data: [workplace assistant](https://huggingface.co/datasets/nvidia/Nemotron-RL-agent-workplace_assistant), [advanced calculations](https://huggingface.co/datasets/nvidia/Nemotron-RL-math-advanced_calculations), both CC BY 4.0
9. Styles et al. (2024). *WorkBench: a Benchmark Dataset for Agents in a Realistic Workplace Setting.* [arXiv:2405.00823](https://arxiv.org/abs/2405.00823)
10. Guo et al. (2017). *On Calibration of Modern Neural Networks.* ICML. [arXiv:1706.04599](https://arxiv.org/abs/1706.04599)
11. Hesterberg (2014). *What Teachers Should Know about the Bootstrap.* [arXiv:1411.5279](https://arxiv.org/abs/1411.5279)
12. Google (2026). *Gemma 4 12B*, our file: [gemma-4-12B-it-qat-q4_0-gguf](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf)
13. Qwen team (2026). *Qwen3.5 9B*, our file by Unsloth: [Qwen3.5-9B-GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF)
