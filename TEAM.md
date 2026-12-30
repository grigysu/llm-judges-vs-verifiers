# Running the open models (for teammates)

You run two open models as agents and two as judges, on your own free NVIDIA key. It is about 20 minutes of setup, then commands that run by themselves. No Claude account, GPU or WSL2 needed.

`qwen` always means Qwen4 on NVIDIA. `qwen-9b` is another model, Qwen3.5 9B, whose runs are already in the project.

## Set up once

1. Accept the GitHub invitation. If you don't have git and uv yet, install them, then open a new PowerShell window:
   ```powershell
   winget install --id Git.Git -e
   winget install --id astral-sh.uv -e
   ```
2. Download the project. GitHub asks you to sign in the first time:
   ```powershell
   git clone https://github.com/grigysu/llm-judges-vs-verifiers.git
   cd llm-judges-vs-verifiers
   ```
3. Install the gateway and judges, then NeMo Gym (about 850 MB):
   ```powershell
   uv sync
   uv sync --project collect
   ```
4. Make a free account at build.nvidia.com (it asks for an SMS check) and create an API key. Copy `.env.example` to `.env` and put the key after `NVIDIA_API_KEY=`. Git ignores `.env`, so your key stays on your PC.
5. Look at the top right of build.nvidia.com for your requests-per-minute limit. If it is below 40, lower `rpm: 30` under `nvidia` in `config/models.yaml`.

## Every time

Get the latest version, then start the gateway and leave this window open:

```powershell
git pull --rebase --autostash
uv run python -m gateway serve
```

Type everything below in a second window.

## 1. Try it first (about 10 minutes)

```powershell
uv run --project collect python collect/run.py --set pilot --agents qwen bolt
```

It prints how many tasks each agent passed. If it says some did not finish, run the same line again: finished calls are saved and never repeated.

## 2. Run the agents

```powershell
uv run --project collect python collect/run.py --set main --agents qwen bolt
```

Share the four new files:

```powershell
git add data/rollouts/main
git commit -m "Add Qwen and Bolt runs"
git pull --rebase --autostash
git push
```

## 3. Run the judges

First check that `data/rollouts/main` has all 18 files: 9 agents x 2 environments. If not, wait for the others and run `git pull --rebase --autostash` again.

```powershell
uv run --project collect python collect/disputed.py
uv run python -m judge import data/rollouts/main --out data/trajectories/main
uv run python -m judge run --mode pointwise --judges qwen lightning --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge run --mode rubric --judges qwen lightning --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge run --mode pairwise --judges qwen lightning --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge run --mode final_state --judges qwen lightning --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge edit --trajectories "data/trajectories/main/*.jsonl"
uv run python -m judge run --mode pointwise --judges qwen lightning --trajectories "data/trajectories/edited/*.jsonl" --out data/judgments/edited
```

Share the verdicts, with a table of how many calls and tokens they took:

```powershell
uv run python -m gateway stats --save data/costs/nvidia.csv
git add data/judgments data/costs data/disputed.csv
git commit -m "Add Qwen and Lightning verdicts"
git pull --rebase --autostash
git push
```

Some of these lines grade a sample that the program picks by itself: 200 pairs, 300 runs for `final_state`, and 100 runs for the bias tests (the two `edit` lines). Everyone gets the same sample, but only if `data/trajectories/main` holds all 18 files. Each `main` line starts with "1260 trajectories from 9 agents" when it is right. If you see fewer, stop and get the missing files first.

## 4. Check 50 runs by hand

All three of us do this, alone, to find out whether the checker itself is right. It doesn't need a key or the gateway, so you can do it at any time, and stop and continue later.

1. Get the latest version, then open the sheet:
   ```powershell
   git pull --rebase --autostash
   start audit/sheet.html
   ```
2. Read the rules on the first page and mark each run Pass, Fail or Can't tell. Don't open `audit/key.csv` and don't compare answers yet.
3. Press **Save my answers** at the end. Move the file from your downloads folder and share it:
   ```powershell
   move "$HOME\Downloads\hand-check-*.csv" audit\answers
   git add audit/answers
   git commit -m "Add my hand check"
   git pull --rebase --autostash
   git push
   ```

When all three files are there, one of us runs `uv run python -m audit score`. Then we look at the runs in `audit/results.md` together.

## If something goes wrong

| You see | Do this |
|---|---|
| `NVIDIA_API_KEY is not set` | Check `.env`, then restart the gateway |
| `401` or `Unauthorized` | The key in `.env` is wrong or incomplete. Fix it, then restart the gateway |
| `The judges' instructions are not the locked ones` | Something in the `judge` folder changed. Run `git checkout judge`, then the same line again |
| `The gateway is not running` | Start it in another window, as shown above |
| `model_blocked` or many 429s | NVIDIA is limiting you. Wait 15 minutes and run the same line again |
| The PC slept or restarted | Start the gateway and run the same line again. It carries on where it stopped |

`uv run python -m gateway stats` shows how many calls are done.
