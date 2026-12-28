"""python -m gateway serve [--offline]   or   python -m gateway stats [--save FILE.csv]"""

import argparse
import csv
from pathlib import Path

import uvicorn

from .app import create_app
from .config import ROOT, load_config, load_env
from .store import Store

COLUMNS = ["run", "model", "calls", "from_cache", "failed", "tries", "limited",
           "prompt_tokens", "completion_tokens", "model_seconds", "usd"]


def print_stats(store: Store) -> None:
    rows = [[str(r[c]) for c in COLUMNS] for r in store.summary()]
    if not rows:
        print("No calls logged yet.")
        return
    widths = [max(len(c), *(len(r[i]) for r in rows)) for i, c in enumerate(COLUMNS)]
    for row in [COLUMNS, *rows]:
        print("  ".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip())


def save_stats(store: Store, path: Path) -> None:
    """The cost table as a small file, because the database itself is not shared."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        table = csv.DictWriter(f, COLUMNS, extrasaction="ignore", lineterminator="\n")
        table.writeheader()
        table.writerows(store.summary())


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m gateway", description=__doc__)
    parser.add_argument("command", choices=["serve", "stats"])
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--config", type=Path, default=ROOT / "config" / "models.yaml")
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "gateway.sqlite")
    parser.add_argument("--offline", action="store_true", help="answer from the cache only; never call a provider")
    parser.add_argument("--save", type=Path, help="with stats: also write the table to this CSV file")
    args = parser.parse_args()

    store = Store(args.db)
    if args.command == "stats":
        print_stats(store)
        if args.save:
            save_stats(store, args.save)
        for b in store.open_batches():
            print(f"Waiting for {b['calls']} half-price calls, sent {b['at'][:16]} UTC ({b['id']}). "
                  "Their cost above is a guess.")
        return
    load_env()
    # Local only: the gateway adds the API key, so nobody else may reach it.
    uvicorn.run(create_app(load_config(args.config), store, offline=args.offline),
                host="127.0.0.1", port=args.port, log_level="warning",
                timeout_graceful_shutdown=3)  # callers may be waiting hours for a batch


if __name__ == "__main__":
    main()
