# Project G: Can LLM Judges Grade Agents?

All LLM calls go through a small local gateway, to hosted APIs or to [your own local model](#use-your-own-local-model). See [REPORT.md](REPORT.md) for the report (a draft, with first results), [PLAN.md](PLAN.md) for the experiments, and [TEAM.md](TEAM.md) if you only run the open models.

## Set up

```
uv sync
```

Copy `.env.example` to `.env` and add your own keys. The Claude models need a sign-in with `ant auth login` or an Anthropic key; the open models need an NVIDIA key. `.env` is not in git.

## Gateway

```
uv run python -m gateway serve
```

It listens on `http://127.0.0.1:8080/v1` and accepts normal OpenAI chat requests. Use a short model name from [config/models.yaml](config/models.yaml), such as `qwen`.

| It does | How |
|---|---|
| Cache | Every good reply is kept in `data/gateway.sqlite`. The same request never goes out twice. |
| Throttle | Even spacing per model and per account. A 429 halves that model's rate and pauses it; the rate recovers later. |
| Stop when blocked | After 5 slowdowns in a row it leaves the model alone for 15 minutes. |
| Retry | Timeouts, 5xx errors and broken replies, up to 8 tries. Errors are never cached. |
| Pin models | Anything not in the config is refused. |
| Cost log | Calls, tries, tokens, time and US dollars per run and model. |
| Spending cap | A paid provider stops at `max_usd`, counted from our own price list since the database was created. Up to `max_concurrent` calls already running can go past it. |

Put a run name and sample number in the address to label costs and to ask for a fresh repeat:
`http://127.0.0.1:8080/r/<run>/<sample>/v1`

```
uv run python -m gateway stats            # cost table
uv run python -m gateway stats --save data/costs/claude.csv   # and a copy to share in git
uv run python -m gateway serve --offline  # cache only, no key or internet needed
```

**Set your real limit.** NVIDIA shows your account's maximum at the top right of build.nvidia.com. Put a slightly lower number in `providers.nvidia.rpm`.

## Judges

```
uv run --project collect python collect/disputed.py
uv run python -m judge import data/rollouts/main --out data/trajectories/main
uv run python -m judge run --mode pointwise --judges opus-5.6 haiku-5.5 --trajectories "data/trajectories/main/*.jsonl"
```

Modes: `pointwise`, `rubric`, `pairwise`, `final_state`. Verdicts go to `data/judgments/<mode>__<judge>.jsonl`.
If some calls fail, run the same command again; finished ones come from the cache.

- For the bias tests, `judge edit` makes 300 copies of 100 runs with a changed final message. Grade them into their own folder:

```
uv run python -m judge edit --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge run --mode pointwise --judges opus-5.6 haiku-5.5 --trajectories "data/trajectories/edited/*.jsonl" --out data/judgments/edited
```

- The judges' instructions are locked (`judge/frozen.json`). If anything in `judge/` changes what a judge sees, the command refuses to run.
- Runs with a disputed expected answer (`data/disputed.csv`, from `collect/disputed.py`) are graded too, but their agreement is shown separately and they are never paired.
- `uv run --project collect python collect/lucky.py` lists maths runs that passed by luck in `data/lucky.csv`. They still count as passed in the scores; the list is for the error analysis.
- A reply that cannot be read is asked for once more, then recorded as `valid: false`.
- `pairwise` picks 200 pairs and `final_state` 300 runs, always the same ones for the same rollouts. Have all rollouts in place first.
- `final_state` shows the judge only what the run left behind. The collector saves that with each rollout, because NeMo Gym does not.

## Results

```
uv run python -m analysis               # the main run, into results/main
uv run python -m analysis --set pilot   # the pilot, into results/pilot
```

It reads the saved verdicts, calls no model and takes a few seconds. It writes `results.md` (tables with short explanations), `numbers.csv` (every number) and the charts as PNG files. Parts whose verdicts are still missing say so, so it can be run at any time.

- Intervals come from drawing whole tasks 10,000 times, with a correction for few tasks. In a simulation they held the true value 95-96% of the time with 140 tasks and 90% with 10. Below 10 tasks there is no interval.
- It stops if verdicts and runs do not belong together: unknown runs, another result than when they were graded, or a run graded twice.
- `tests/planted.py` invents a full experiment with known biases. The tests check that each one is found, and only where it was put.
- `results/pilot` shows that the code works. It has only 3 failed runs, and its verdicts were given before the judges' instructions were locked.

## Hand check

Three people grade 50 runs without seeing the checker's result, to find out how far the checker can be trusted.

```
uv run python -m audit sheet    # makes audit/sheet.html again, always with the runs in audit/key.csv
uv run python -m audit score    # compares audit/answers/*.csv with the checker, into audit/results.md
```

Open `audit/sheet.html` with a double click. It works offline, remembers the answers in that browser and saves them as a CSV file. `audit/key.csv` holds the checker's results, so open it only when everyone is done. `audit/results.md` lists every run where most people and the checker differ, with the expected answer.

## Demo

```
uv run python -m viewer               # the main run, into results/main/viewer.html
uv run python -m viewer --set pilot
```

One HTML file for the talk; it needs no server or internet. It tells three runs in three steps each: what the agent did, what the judges said, what the checker found. Then it shows how often each judge was right. "All runs" lists the rest.

It picks the three runs itself: the judges are right, they disagree, they are all wrong. To choose your own, add `--show` and their ids, which are at the top of each run in the list.

## Claude models

`opus-5`, `opus-5.6`, `sonnet-5`, `sonnet-5.6` and `haiku-5.5` are agents. `opus-5.6` is also the large judge, and `haiku-5.5` the small one. All run at low effort through Anthropic's own API.

- Sign in once with `ant auth login`, or set `ANTHROPIC_API_KEY` in `.env`. A key wins if both exist. Get the `ant` tool with `winget install --id Anthropic.Ant -e`, or see its [quickstart](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart).
- They are paid per call through the API. All Claude calls stop at $48 (`max_usd` in `config/models.yaml`).
- They reject `temperature`, so they run at the default setting while the open judges use 0. Say so in the report.
- Automatic fallback to another Claude model is off on purpose, so every reply comes from the model named.
- For agents, the gateway saves Claude's hidden thinking and returns it with each tool result. A run must therefore start and finish on the same gateway database.
- `opus-5.6` has `batch: true`: its grading calls go out together at half price through Anthropic's Batch API. Replies usually take minutes, at most 24 hours. If you stop the gateway meanwhile, start it again later and repeat the command: it collects the results and pays nothing twice.
- The tool list and the run so far are cached at Anthropic, which makes later turns much cheaper.
- A tool's `strict` flag is ignored for Claude. Forcing a tool call and images are refused.

## Use your own local model

Any server that speaks the OpenAI chat format works, such as llama.cpp, Ollama, LM Studio or vLLM. The model needs tool calls to run as an agent; any chat model can be a judge.

1. Start your server and give the model at least 32,000 tokens of context. The list of office tools alone takes 4,000 to 6,000.
2. Put its address and the model's name in `.env`, then start the gateway (or restart it):
   ```
   LOCAL_URL=http://127.0.0.1:11434/v1
   LOCAL_MODEL=the-name-your-server-uses
   ```
3. In a second window, run it as an agent on the 10 pilot tasks. This prints how many it passed:
   ```
   uv sync --project collect
   uv run --project collect python collect/run.py --set pilot --agents local
   ```
4. Or let it judge our 40 pilot runs. This prints how often it agrees with the checker:
   ```
   uv run python -m judge import data/rollouts/pilot --out data/trajectories/pilot
   uv run python -m judge run --mode pointwise --judges local --trajectories "data/trajectories/pilot/*.jsonl"
   ```

The gateway uses port 8080, and so does llama.cpp unless you tell it otherwise, so start llama.cpp with another `--port`. If the model has a thinking mode, turn it off for agent runs: Gym loses the thinking between tool calls. One reply may take at most 10 minutes, so a large model without a graphics card is too slow.

It needs no key and costs nothing. The results go to `data/local/`, which git ignores, so they never mix with the project's own.

## NeMo Gym agents

Gym 0.7.1 has its own environment in `collect/`, because it needs an older `anthropic` than the gateway.

```
uv sync --project collect
uv run --project collect python collect/run.py --set pilot --agents haiku-5.5 opus-5
```

- It uses Gym's own agent, tools and verifiers, and works on normal Windows without WSL2. NVIDIA does not support that, so keep the version pinned.
- Rollouts go to `data/rollouts/<set>/<env>__<agent>.jsonl`. If some runs fail, repeat the command; finished model calls are free.
- `collect/pick_tasks.py` chose the task sets in `collect/tasks/`. Everyone must use the same files, so do not run it again after the main run starts.
- For repeats, use a new `--sample` number, or they will be cache copies.

## Tests

```
uv run pytest
uv run --directory collect pytest
```

They use a fake provider, so they need no key and no internet.

## Data and licences

- `collect/tasks/` contains tasks from NVIDIA's [Nemotron-RL-agent-workplace_assistant](https://huggingface.co/datasets/nvidia/Nemotron-RL-agent-workplace_assistant) and [Nemotron-RL-math-advanced_calculations](https://huggingface.co/datasets/nvidia/Nemotron-RL-math-advanced_calculations), both under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected 160 tasks, put the maths tasks into Gym's format and worked out their answers with Gym's calculators. The runs in `data/` repeat these tasks.
- `tests/fixtures/` contains example runs from [NVIDIA NeMo Gym](https://github.com/NVIDIA-NeMo/Gym) under [Apache 2.0](licenses/NeMo-Gym-Apache-2.0.txt).
- The people, emails and customers in these files are synthetic, not real.
