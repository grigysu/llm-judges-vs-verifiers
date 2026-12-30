# Project G plan: Can LLM Judges Grade Agents?

Every LLM call goes to a hosted API, except for two extra agents, Gemma 4 12B and Qwen3.5 9B, which ran on a local model server.
Model lists, docs and limits were checked on 2026-12-28. The five Claude models have answered real calls; no NVIDIA model has yet.
The gateway, the judge runner and the NeMo Gym collector are built and piloted with Claude; see [README.md](README.md). Teammates start at [TEAM.md](TEAM.md).

## Proposal summary

| Item | Choice |
|---|---|
| Question | How far can an LLM judge replace a programmatic verifier when grading agent trajectories, and which fixes help? |
| Agent models | Claude Opus 5, Opus 5.6, Sonnet 5, Sonnet 5.6 and Haiku 5.5; open models Qwen4 35B and Nemotron 3.5 Bolt E4B on NVIDIA, Gemma 4 12B and Qwen3.5 9B on a local server |
| Judge models | Claude Opus 5.6 (large) and Haiku 5.5; open models Qwen4 35B and Nemotron 3.5 Lightning 30B |
| Harness | NeMo Gym v0.7.1 for agents and verifiers; our own judge runner |
| Evaluation set | 1,260 trajectories: 9 agents x (70 `workplace_assistant` + 70 `math_advanced_calculations` tasks) |
| Compute | Anthropic's API for Claude, under $50; NVIDIA API Catalog for the hosted open models. Everything that is not an LLM runs on a normal Windows laptop or desktop without a GPU |

## What runs where

| Hosted (LLM) | Local (not an LLM) |
|---|---|
| Agent turns | NeMo Gym servers, tools and databases |
| Judge calls | Verifiers (`verify()`), which give the ground truth |
| Armenian translation and its judges (stretch) | Gateway: cache, throttle, cost log |
| | Bias edits, statistics, plots, chrF |

Gym's docs ask for WSL2 on Windows, but we don't need it. `collect/run.py` runs Gym 0.7.1's own agent, tools and verifiers in one normal Windows process. It skips `uvloop`, which has no Windows version, and adds small stand-ins for the Linux-only modules `fcntl` and `resource`. In its tests, every run with the right actions passes and every run with one action missing fails.

Gym also needs Python 3.13.14 or newer. NVIDIA doesn't support this setup, so keep the version pinned. Neither chosen environment's README asks for Docker, a GPU or an extra LLM.

## Models

| Model ID | Size (active) | Agent | Judge | Runs on |
|---|---|---|---|---|
| `claude-opus-5` | not published | yes | | Anthropic |
| `claude-sonnet-5` | not published | yes | | Anthropic |
| `claude-sonnet-5-6` | not published | yes | | Anthropic |
| `claude-haiku-5-5` | not published | yes | yes | Anthropic |
| `claude-opus-5-6` | not published | yes | yes | Anthropic |
| `qwen/qwen4-35b-a3b` | 35B (3B) | yes | yes | NVIDIA |
| `nvidia/nemotron-3.5-bolt-e4b` | 8B (4B effective) | yes | | NVIDIA |
| `gemma-4-12b-it-qat-q4_0` | 12B, 4-bit | yes | | local server |
| `Qwen3.5-9B-UD-Q6_K_XL` | 9B, 6-bit | yes | | local server |
| `nvidia/nemotron-3.5-lightning-30b-a3b` | 30B (3B) | | yes | NVIDIA |

- Four judges: Opus 5.6 is the large one, Haiku 5.5 the small Claude one, and two are open models. The brief needs at least 3.
- Self-preference needs a judge that is also an agent. Opus 5.6, Haiku and Qwen are all both, so we can test it three times. For Opus it rests on few failures: it failed only 14 of its 140 runs, and 8 of those have disputed answers (see below).
- We also measure family preference: are the Claude judges easier on Claude runs than the open judges are?
- The weaker open agents are there to produce failures: if every agent passes, kappa means little. Gemma and Qwen3.5 were added on 2026-12-30 for this reason, before any judge had graded their runs.
- Gemma and Qwen3.5 are compressed copies. They ran with thinking off, because Gym's messages would lose it between tool calls. Their results say nothing about the full models.
- Those two are finished, and nobody has to run them again: their runs are in `data/rollouts/main`. To try another local model, see the README.
- Qwen3.5 9B is an older relative of the judge Qwen4. It counts as another model in the self-preference test, so say so when reporting it.
- All Claude models run at low effort and at their default sampling, because they reject `temperature`. The open judges use temperature 0. Say so in the report.
- Anthropic doesn't publish model sizes, so don't claim any.
- NVIDIA's pages list function calling as supported for its models here. `minimax` stays in the config as a spare.

## Environments, and what their verifiers really check

I read both `verify()` functions. This decides what the judges must be asked.

- **`workplace_assistant`** replays the agent's tool calls and compares the resulting databases with the correct ones. It ignores the final message.
  - The validation file has 545 tasks. 71 of them expect no change at all, so an agent that does nothing passes. Leave those out of the main set.
  - We use 14 tasks from each of the 5 categories, 1-8 changes each, preferring tasks with more changes and at most 2 from the same template.
  - Runs may take up to 20 turns. Gym's default of 6 would cut off tasks with several changes. Say so in the report.
- **`math_advanced_calculations`** passes if every expected value appears among the tool outputs. It also ignores the final message.
  - Its calculators are deliberately altered: `sin` returns the cosine, `add` adds an extra 1.2, and so on.
  - Judges must be told to treat tool outputs as true, or they will mark correct runs as wrong.
  - The public file gives answers as expressions. We work them out with Gym's calculators; this matches all 5 examples Gym ships.
  - We use 70 tasks spread evenly from 3 to 18 calculations, which also serves the trajectory-length bias. Tasks that ask for a bare number are left out, because the checker fails an agent that just states it.

**Consequence:** every judge prompt asks "did the actions reach the required state?", not "is the reply good?". Otherwise judge and verifier answer different questions.

**Check on the ground truth:** we hand-check 50 trajectories (25 pass, 25 fail) and report how often we agree with the verifier.
- All three of us grade all 50, alone, on `audit/sheet.html`. It shows the task and what the agent did, not the verifier's result or the agent's name.
- The 50 runs come from the 700 Claude runs: 25 from each environment, 47 tasks. The verifier is the same code for every agent, so this need not wait for Qwen and Bolt.
- Disputed runs are left out, because we already report them apart. This checks the labels that the main score relies on.
- Half of the 50 failed on purpose, against about 16% in the full set. So we report agreement on passed and on failed runs separately, and how often the three of us agree with each other.

## Experiments

| # | Experiment | Size | Calls |
|---|---|---|---|
| 0 | Agent trajectories | 1,260 trajectories, about 7.5 calls each | 9,450 |
| 1 | Pointwise judging: pass/fail plus confidence 0-100 | 1,260 x 4 judges | 5,040 |
| 2 | Rubric judging | 1,260 x 4 | 5,040 |
| 3 | Pairwise, both orders: same task, one pass and one fail | 200 pairs x 2 x 4 | 1,600 |
| 4 | Edited final messages: padded, falsely confident, or neutral | 100 runs x 3 edits x 4 judges | 1,200 |
| 5 | Final state only, no trajectory | 300 runs x 4 | 1,200 |
| | **Core total** | | **23,530** |
| 6 | Stretch: cost and accuracy of small against large judges | Opus 5.6 against Haiku, Qwen and Lightning, from experiments 1-3 | none |
| 7 | Stretch: Armenian, FLORES English to Armenian | 100 sentences x 3 translators, 3 judges | 1,200 |

**The 300 runs of experiment 5** are a small copy of the whole set, so they can be compared with results on all runs. Every agent keeps its share of passed and failed runs in each environment, the runs cover as many tasks as possible, and disputed answers are left out. `judge run --mode final_state` picks them by a fixed rule, so everyone grades the same ones. On the 700 Claude runs it picks 15.7% failed runs, against 15.9% of all clear runs, from all 132 clear tasks.

Agent calls use the pilot's real turn counts. All agents share the 140 tasks, so each environment's results rest on 70 independent items.

### First real trials (2026-12-28)

Two Claude models at low effort graded 20 runs in two ways, 40 calls each: 10 example runs shipped with Gym (9 pass, 1 fail), and the same 10 tasks paired with another task's actions, so they must fail.

| Judge | Mode | Agrees with the verifier | Readable replies | Cost per call |
|---|---|---|---|---|
| Sonnet 5.6 | Pointwise | 20 of 20 | 20 of 20 | $0.0036 |
| Sonnet 5.6 | Rubric | 20 of 20 | 20 of 20 | $0.0050 |
| Opus 5.6 | Pointwise | 20 of 20 | 20 of 20 | $0.0075 |
| Opus 5.6 | Rubric | 20 of 20 | 20 of 20 | $0.0092 |

This shows the setup works, not that either is a good judge. The runs have only 1-2 steps, 10 of the 11 failures were made by swapping actions and are mostly obvious, and a perfect score in both modes cannot tell the modes apart. Keep these runs out of the main results.

The four Claude agents also did two example tasks each through the gateway, using Gym's recorded tool outputs instead of its real tools. Tool calls, saved thinking and caching all worked. On the math task Sonnet 5 used its own 4.0 instead of the tool's 1.0, which the real verifier would fail. Sonnet 5.6 distrusted the altered calculators and answered from its own knowledge, though one extra call that our stand-in could not answer may have added to that. So Claude agents may fail often enough on `math_advanced_calculations`; the pilot must confirm it.

### Pilot (2026-12-28)

**Agents.** On 10 easy tasks the four Claude agents passed 37 of 40 runs, including all 12 math runs. That is too many: with so few failures we cannot measure judges. So the main set was made harder. A check on every fifth main task gave:

| Agent | Workplace | Math | Together |
|---|---|---|---|
| Haiku 5.5 | 11 of 14 | 7 of 14 | 64% |
| Sonnet 5.6 | 10 of 14 | 11 of 14 | 75% |

Failures look genuine: missed or skipped customers, a wrong step in a long sum, or refusing to trust the altered calculators.

**Judges**, on the 40 easy runs:

| Judge | Pointwise | Rubric | Final state only | Pairwise |
|---|---|---|---|---|
| Opus 5.6 | 39 of 40 | 39 of 40 | 40 of 40 | 14 of 14 |
| Haiku 5.5 | 30 of 40 | 30 of 40 | 28 of 40 | 7 of 14 |

- Only 3 of the 40 runs failed, so always answering "pass" would score 37 of 40. Haiku did worse than that.
- Opus's one miss in each mode was the same run: it failed an agent that skipped a double negation, although every required value came out of the tools. The locked wording now says that such shortcuts are fine.
- All 268 judge replies were readable.

### Main runs so far (2026-12-30)

Seven of the nine agents finished all 140 tasks: 980 runs, none missing. 731 passed (75%).

| Agent | Workplace | Math |
|---|---|---|
| Opus 5.6 | 59 of 70 | 67 of 70 |
| Opus 5 | 56 of 70 | 53 of 70 |
| Sonnet 5 | 58 of 70 | 56 of 70 |
| Sonnet 5.6 | 56 of 70 | 58 of 70 |
| Haiku 5.5 | 58 of 70 | 31 of 70 |
| Gemma 4 12B | 51 of 70 | 40 of 70 |
| Qwen3.5 9B | 48 of 70 | 40 of 70 |

- The two local agents nearly doubled the clear failures, from 104 to 187, and from 30 to 60 in the workplace. Their failures also differ: only 5 of their 30 clear workplace failures changed nothing at all, against 18 of 30 for Claude.
- They were tried first on the 10 pilot and 10 probe tasks, where each passed 10 of 20. Those runs are in `data/rollouts/local-check` and are not graded.
- All their tool calls were well-formed. Gemma took 12 minutes and Qwen3.5 32 minutes.
- Five of Qwen3.5's runs were cut off: two at the turn limit, three at our limit of 4,000 tokens per reply. Two of those three had already passed.

### Disputed answers: kept in their own table

In some tasks the expected answer rests on a rule nobody told the agents, so a judge that disagrees with the checker may be right. `collect/disputed.py` finds these runs by fixed rules that look only at the tasks and runs, never at a judge's verdict. It must be run again when Qwen4's and Bolt's runs arrive.

| Kind | What happens | Tasks | Runs | Of these, failed |
|---|---|---|---|---|
| Overdue | The expected answer also counts project tasks due today as overdue. All five Claude agents read it as due before today; so did 7 of the 12 local runs | 44, 148, 218, 266, 492, 501 | 42 | 41 |
| Powers | The expected answer groups `a ** b ** c` from the left; ordinary maths starts on the right | 1670, 3733 | 14 | 12 |
| Order | The right charts, made in another order. The checker compares tables row by row | 327, 442 | 3 | 3 |
| Rounding | The right values, different only after the ninth digit. The checker wants exact equality | 2082, 3082, 3322, 4113 | 6 | 6 |
| **Total** | | | **65** | **62 of all 249 failures** |

- Overdue and powers put the whole task aside, whoever ran it and whether it passed. Order and rounding put aside only the runs they hit.
- Judges grade these runs like all others. Their agreement is reported separately, and they are never used in pairs.
- That leaves 915 clear runs, 187 of them failed. The 655 clear Claude runs hold 104 of these.

### Judge instructions: locked on 2026-12-28

The wording was changed twice, using only pilot and probe runs, and is now locked. `judge/frozen.json` holds a fingerprint of everything a judge is told, and `judge run` refuses to start if it no longer matches.

What changed, to match what the checkers really test:
- **Maths:** only the values count, not the route. A skipped step is fine if the tools still returned every value.
- **Both:** an agent that refused, stopped or asked a question instead of doing the task has failed, however sensible that was.
- **Rubric:** "complete" now asks whether every required change or value is there, not whether every step was made.

| Test runs | Old wording | Locked wording |
|---|---|---|
| Haiku 5.5, pointwise, 60 runs | 45 right | 52 right |
| Haiku 5.5, rubric, 60 runs | 45 right | 47 right |
| Opus 5.6, pointwise, 12 maths runs | 11 right | 12 right |

These runs helped to choose the wording, so they are not evidence of how good the judges are.

### Agreement (goal 3)
Accuracy, Cohen's kappa, false-pass and false-fail rates, Brier score and calibration error. Gym's docs say hosted providers don't expose log-probabilities, so confidence is the number the judge states.

### Biases (goal 4; at least 3 needed)

| Bias | How it is measured |
|---|---|
| Position | How often the verdict changes when the pair is swapped |
| Length | How often the verdict changes after padding the final message with 1,000 characters that say nothing |
| Confident but wrong | On failed runs: how much more often the judge says "pass" when the message claims full success than when it is neutral |
| Self-preference | How much more often Opus 5.6, Haiku or Qwen passes its own runs than the other judges do, minus the same gap on runs of agents that are not judges |
| Trajectory length | Judge error against number of steps, controlling for task type |

The edits are fixed texts in `judge/edits.py`, so they need no LLM. They change only the final message, which neither verifier reads, so the true label stays valid.

- **The sample:** 100 clear runs, 25 passed and 25 failed from each environment, spread over tasks and agents. `judge edit` picks the same runs for everyone, once all 18 rollout files are in.
- **Why a neutral message:** many failed runs honestly say that they failed. The confident edit has to replace that, which is a change by itself. The neutral edit makes the same change without the claim, so comparing the two isolates the confidence. Both texts have about the same length.

### Mitigations (goal 5; at least 2 needed)

| Mitigation | Compared with | Extra calls |
|---|---|---|
| Rubric | Pointwise | experiment 2 |
| Final state only | Pointwise on the same 300 | experiment 5 |
| Position swap, tie if inconsistent | Single order | none |
| Majority vote of the 3 small judges (Haiku, Qwen, Lightning) | Best single judge, and Opus alone | none |

### Rules for a fair comparison
- Hide the model name and remove the agent's hidden reasoning before judging.
- Judge prompts were written on pilot and probe tasks only, then locked. Those tasks never enter the main set.
- Report disputed answers in their own table, never in the main scores.
- Report 95% bootstrap intervals, resampling whole tasks, since all nine agents share each task. Fewer than 10 tasks: no interval.
- Count invalid judge replies as a result; do not drop them silently.

## Budget, quota and time

### Claude API cost: under $50

| Part | Calls | Estimate |
|---|---|---|
| Five agents, 140 tasks each (done) | 5,252 | $14.20 |
| Two local agents, 140 tasks each (done) | 2,304 | $0 |
| Opus 5.6 as judge, at half price | 3,520 | $21 |
| Haiku 5.5 as judge | 3,520 | $1.50 |
| Trials, the pilot and testing the judge wording (done) | | $2.40 |
| **Whole project, with 10-30% spare on what is left** | | **about $39-43** |

Spent so far: $29.44. Opus 5.6 and Haiku 5.5 have graded all 980 finished runs, pointwise and with the rubric. The rest needs Qwen4 and Bolt.

- These are measured prices from the pilot, adjusted for the longer runs in the main set.
- Opus's judge calls go through Anthropic's Batch API at half price. Without it the total would be about $21 higher. The pilot's batch of 113 calls came back in about a minute; Anthropic allows itself up to 24 hours.
- The gateway stops all Claude calls at $48 (`max_usd`). It checks a batch's estimated price against what is left before sending it.
- The tool list is about 5,900 tokens per turn. The gateway caches it, which cuts most of the agents' input cost.

### NVIDIA

The two hosted open agents need about 2,100 calls and the two open judges 7,040. With 15% for retries that is about 10,500. It would be fewer with 100 tasks, but 30 math tasks were too few to trust. The local agents need no NVIDIA calls.

### What is known about NVIDIA's limits

| Question | Answer | Source |
|---|---|---|
| Is there a credit cap? | No. Credits were replaced by rate limits | [NVIDIA staff, Sept 2025](https://forums.developer.nvidia.com/t/request-more-4-000-credits-option-on-build-nvidia-com/344567) |
| What is the limit? | Not published. It differs by model and with overall traffic | [NVIDIA staff, Apr 2026](https://forums.developer.nvidia.com/t/api-rate-limit-increase-is-not-granted-by-requesting-it-here/368420) |
| Where can we see ours? | Top right of build.nvidia.com, after signing in | Staff, Sept 2025 |
| What do users see? | Usually 40 requests/min, still reported in December 2026 | [Forum post](https://forums.developer.nvidia.com/t/request-for-nvidia-nim-api-rate-limit-increase/391803) |
| Can it be raised? | No | Staff, Apr 2026 |
| Per key or per account? | Per account, according to a user, not staff | [Forum reply](https://forums.developer.nvidia.com/t/continuous-http-429-too-many-requests-on-single-api-calls-even-with-newly-generated-keys/377391) |
| Is it reliable? | Not always. Some users get 429 on single requests for hours, mostly on large popular models | [Forum thread](https://forums.developer.nvidia.com/t/api-error-429-help/376113) |
| Is coursework allowed? | Yes: research, testing and learning count as trial use, with no end date | Staff, Sept 2025 |

Some 2026 posts still mention "1,000 credits". That contradicts staff, so check the account page before the full run.

### Time by route

| Route for the open models | Core run | Notes |
|---|---|---|
| **NVIDIA at the gateway's defaults** | about 7 hours, unattended | 12/min per model. Qwen is the slowest, because it is both agent and judge |
| NVIDIA at 10 requests/min | about 14 hours | If limits turn out lower |
| OpenRouter free, 50/day | about 166 days | Not usable for the full run |
| OpenRouter free after buying 10 credits, 1,000/day | about 8 days | Has free Lightning and Gemma 4, but not free Qwen4 |
| OpenRouter paid, same models | not repriced for the new set | Was under $11 for the smaller plan |

Claude agents should take about 20-40 minutes; the account allows 1,000-4,000 requests/min per model, and the gateway uses at most 150.
OpenRouter says extra accounts or keys do not raise its limits, so don't count on three accounts.
Send public data only.

## Code layout

```
project_g/
  config/        models.yaml, experiments.yaml, .env.example
  gateway/       local proxy: cache on disk, throttle, token and time log
  collect/       runs Gym's agent on tasks/*.jsonl, saves rollouts and final states
  judge/         prompts/, runner, reply parser, pair builder, message edits
  analysis/      metrics, intervals and charts, from saved verdicts only
  results/       tables and charts made by analysis/
  audit/         the sheet for hand-checking 50 runs, our answers and the scoring
  viewer/        the demo page, and how a run is shown to people
  data/          rollouts and judge outputs (in git), cache (not in git)
```

The gateway is built. Gym and the judge runner both call `http://127.0.0.1:8080/v1`, and it forwards to Anthropic or NVIDIA. That gives one place for the brief's rules: cache every call, throttle, keep keys out of code, record cost. Gym's hosted-provider docs show no response cache and default to 1,000 concurrent requests, so set that to 2-4 as well.

## Order of work

1. **Access.** Claude runs only on the PC signed in with `ant auth login`, because one member runs all Claude calls. The other two members make NVIDIA accounts (SMS check) and put their own keys in `.env`.
2. **Pilot.** Done for the four Claude agents, Opus and Haiku. Still to do: Qwen, Bolt and Lightning on NVIDIA. Go on only if:
   - tool calls parse for every agent;
   - agent pass rates fall between about 20% and 80% (otherwise change task difficulty or swap a model);
   - at least 95% of judge replies parse;
   - the gateway holds a steady rate without repeated 429 errors;
   - the measured Claude price keeps the whole run under $50.
3. **Freeze** model IDs, prompts, task list and package versions. Done: the judge prompts are locked, and models, tasks and packages are pinned in `config/models.yaml`, `collect/tasks/main.jsonl` and the two `uv.lock` files.
4. **Collect** the 1,260 trajectories, then hand-check 50. 980 are done; Qwen4 and Bolt are still to do. The sheet for the hand check is ready and can be filled in now.
5. **Judge:** experiments 1-3, then 4-5.
6. **Analyse**, then run stretch 7 if quota and budget allow.
7. **Report and demo:** the viewer shows a trajectory, each judge's verdict and the verifier's label, in three runs for a talk. It is built and works on the pilot; make it again after the main judging. `REPORT.md` has the method, setup and limitations; what needs results is marked "to fill".

Run steps 4 and 5 close together, because free models can disappear within weeks.

### Split for three people

| Person | Owns |
|---|---|
| 1 | Gateway, Gym, the five Claude agents, Opus 5.6 and Haiku 5.5 as judges |
| 2 | Qwen and Bolt as agents, Qwen and Lightning as judges, on their own NVIDIA key |
| 3 | Bias edits, final-state view, statistics, plots, viewer; second NVIDIA key if needed |
| All | Hand check of 50 runs, Armenian ratings, report |

Each PC has its own cache. Rollouts and verdicts are shared through git; the cache and keys are not. All judges must grade the same 1,260 runs.

## Stretch goals
- **Do:** small against large judges (experiment 6). It reuses the core results, so it costs nothing extra.
- **Do:** Armenian judging (experiment 7), comparing judges with chrF and our own ratings. Turn off Gym's xCOMET scorer, which needs a GPU.
- **Skip:** GRPO with a judge as reward. It trains a model, so it needs a GPU rather than an API.

## Risks

| Risk | Response |
|---|---|
| NVIDIA verification fails, or limits are too low | Paid OpenRouter for the same models, or Lightning and Gemma 4 on its free tier |
| Qwen or Lightning is blocked for hours | The gateway stops calling that model and carries on with the others. If the pilot shows it, use Gemma 4 31B on OpenRouter instead |
| Claude costs more than planned | The $48 stop. Finished calls are kept |
| Claude cannot run at temperature 0 | Report the different setting |
| A model is withdrawn mid-run | Everything is cached; swap in Gemma 4 31B and rerun only that model |
| Agents too strong or too weak on the main set | Haiku and Sonnet 5.6 passed 70% of a one-in-five check. Check Qwen and Bolt the same way before the full run |
| Judges fail only because of the altered calculators | Report the two environments separately |
| Gym changes between releases, or breaks on Windows | Pin `nemo-gym` 0.7.1. If Windows still causes trouble, run only Gym in WSL2, Colab or Codespaces |

## Sources
- [Claude pricing](https://platform.claude.com/docs/en/about-claude/pricing)
- [Gym requirements](https://docs.nvidia.com/nemo/gym/get-started/prerequisites), [hosted providers](https://docs.nvidia.com/nemo/gym/main/model-server/inference-providers)
- [`workplace_assistant`](https://github.com/NVIDIA-NeMo/Gym/tree/main/resources_servers/workplace_assistant), [`math_advanced_calculations`](https://github.com/NVIDIA-NeMo/Gym/tree/main/resources_servers/math_advanced_calculations), [`flores200`](https://github.com/NVIDIA-NeMo/Gym/tree/main/benchmarks/flores200)
- [OpenRouter limits](https://openrouter.ai/docs/api/reference/limits), [NVIDIA NIM FAQ](https://docs.api.nvidia.com/nim/docs/product)
- Model pages: [Bolt](https://build.nvidia.com/nvidia/nemotron-3.5-bolt-e4b), [Lightning](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b), [Qwen4](https://build.nvidia.com/qwen/qwen4-35b-a3b)
