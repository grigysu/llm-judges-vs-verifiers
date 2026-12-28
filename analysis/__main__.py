"""Statistics and charts from saved verdicts. Calls no model.

  python -m analysis                      # the main run
  python -m analysis --set pilot          # the pilot
"""

import argparse
import sys
from pathlib import Path

from .charts import draw_all
from .load import load, load_costs
from .report import write
from .stats import Bootstrap
from .tables import everything

VERDICTS = {"main": [Path("data/judgments"), Path("data/judgments/edited")], "pilot": [Path("data/judgments/pilot")]}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m analysis", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--set", default="main", help="folder name in data/rollouts, and in results/")
    parser.add_argument("--verdicts", type=Path, nargs="+", help="folders with <mode>__<judge>.jsonl files")
    parser.add_argument("--disputed", type=Path, default=Path("data/disputed.csv"))
    parser.add_argument("--costs", type=Path, default=Path("data/costs"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    verdicts = args.verdicts or VERDICTS.get(args.set) or [Path("data/judgments") / args.set]
    data = load(verdicts, Path("data/rollouts") / args.set, args.disputed)
    lines = everything(data, Bootstrap(data.tasks), load_costs(args.costs))
    out = args.out or Path("results") / args.set
    charts = draw_all(lines, out)
    write(lines, data, out, args.set)
    print(f"{len(data.runs)} runs, {len(data.grades)} verdicts, {len(data.picks)} pair answers. "
          f"Wrote results.md, numbers.csv and {len(charts)} charts to {out}")
    if data.unanswered:
        print(f"{len(data.unanswered)} calls got no answer. Run the judge command again to fill the gaps.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
