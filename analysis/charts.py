"""The charts, as PNG files. Every row is named and carries its number, so nothing depends on colour alone."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .load import judge_order
from .names import ENVS, MODES, judge_name, missing, number, one, pick
from .tables import GRADING, LARGE

INK, SOFT, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"  # told apart by colour-blind readers too
COLOR = {"pointwise": BLUE, "rubric": ORANGE, "final_state": AQUA}
ROW = 0.27  # inches for one dot and its number
STYLE = {"font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9, "text.color": INK, "axes.edgecolor": AXIS,
         "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": INK, "axes.titlesize": 10,
         "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False,
         "axes.spines.right": False, "axes.spines.left": False, "axes.grid": True, "grid.color": GRID,
         "grid.linewidth": 0.7, "axes.axisbelow": True, "xtick.major.size": 0, "ytick.major.size": 0,
         "figure.dpi": 200, "savefig.facecolor": "white"}


def judges_in(lines: list[dict], *tables: str) -> list[str]:
    found = {x["judge"] for x in lines if x["table"] in tables}
    return sorted(found, key=lambda j: (j == "vote", judge_order(j)))


def dot(ax, y: float, x: dict, color: str, style: str) -> None:
    if x["low"] is not None:
        ax.plot([x["low"], x["high"]], [y, y], color=color, lw=2, solid_capstyle="round", zorder=2)
    ax.plot(x["value"], y, "o", color=color, ms=7, mec="white", mew=1.2, zorder=3, clip_on=False)
    ax.annotate(number(x["value"], style), (1, y), xycoords=("axes fraction", "data"), xytext=(6, 0),
                textcoords="offset points", va="center", color=SOFT, fontsize=8)


def rows_axis(ax, names: list[str], at: list[float], bottom: float, style: str, named: bool = True) -> None:
    ax.set_yticks(at, names if named else [""] * len(at))
    ax.set_ylim(bottom, -0.6)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_locator(MaxNLocator(4, steps=[1, 2, 2.5, 5, 10]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: number(v, style)))


def not_yet(ax, text: str = "Not run yet") -> None:
    ax.text(0.5, 0.5, text, transform=ax.transAxes, ha="center", va="center", color=SOFT)
    ax.tick_params(labelbottom=False)  # not set_xticks([]): panels can share their axis
    ax.grid(visible=False)


def head(fig, title: str, below: str, handles: list | None = None) -> None:
    """Title, one line of explanation and the legend, at fixed distances from the top edge."""
    height = fig.get_figheight()
    fig.text(0.012, 1 - 0.10 / height, title, fontsize=12, fontweight="bold", va="top")
    fig.text(0.012, 1 - 0.36 / height, below, fontsize=9, color=SOFT, va="top")
    if handles:
        fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.004, 1 - 0.54 / height), ncols=len(handles),
                   frameon=False, handletextpad=0.3, columnspacing=1.6, borderaxespad=0, borderpad=0.4)


def canvas(columns: int, body: float, *, rows: int = 1, legend: bool = False, width: float = 8, left: float = 1.25,
           gap: float = 0.62, foot: float = 0.5, **options):
    """Panels with sizes in inches, so labels keep their room whatever the number of rows."""
    top = 1.1 if legend else 0.85
    between = 0.55
    height = top + rows * body + (rows - 1) * between + foot
    fig, axes = plt.subplots(rows, columns, figsize=(width, height), squeeze=False, **options)
    panel = (width - left - 0.55 - gap * (columns - 1)) / columns
    fig.subplots_adjust(left=left / width, right=1 - 0.55 / width, top=1 - top / height, bottom=foot / height,
                        wspace=gap / panel, hspace=between / body)
    return fig, axes


def by_judge(lines, title, below, panels, style="share", reference=None, name_reference=""):
    """One panel for each of `panels` (title, filter); inside, judges as rows and ways of judging as colours."""
    judges = [j for j in judges_in(lines, "agreement")]
    rows, y = [], 0.0
    for judge in judges:
        modes = [m for m in GRADING if pick(lines, table="agreement", judge=judge, mode=m)]
        rows.append((judge, [(m, y + i) for i, m in enumerate(modes)]))
        y += len(modes) + 0.7
    modes = [m for m in GRADING if any(m == mode for _, ys in rows for mode, _ in ys)]
    handles = [Line2D([], [], color=COLOR[m], marker="o", ms=6, lw=2, label=MODES[m]) for m in modes]
    if reference is not None:
        handles.append(Line2D([], [], color=SOFT, lw=1.5, ls=(0, (4, 2.7)), label=name_reference))
    fig, axes = canvas(len(panels), y * ROW, legend=True, foot=0.35, sharex=True)
    shown_lines = [x for _, where in panels for x in pick(lines, table="agreement", **where) if not missing(x)]
    if any(x["low"] is None for x in shown_lines):
        below += " No line: too few tasks for an interval."
    for n, (ax, (name, where)) in enumerate(zip(axes[0], panels)):
        ax.set_title(name)
        shown = 0
        for judge, ys in rows:
            for mode, at in ys:
                x = one(lines, table="agreement", judge=judge, mode=mode, **where)
                if not missing(x):
                    dot(ax, at, x, COLOR[mode], style)
                    shown += 1
        rows_axis(ax, [judge_name(j) for j, _ in rows], [sum(a for _, a in ys) / len(ys) for _, ys in rows],
                  y - 0.7 - 0.4, style, named=n == 0)
        if not shown:
            not_yet(ax, "No failed runs")
        elif reference is not None:
            line = reference if isinstance(reference, float) else one(lines, table="agreement", metric=reference,
                                                                      env=where["env"])["value"]
            ax.axvline(line, color=SOFT, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
    head(fig, title, below, handles)
    return fig


def agreement(lines):
    envs = [e for e in ENVS if e != "all" and pick(lines, table="agreement", env=e)]
    return by_judge(lines, "How often each judge agrees with the verifier",
                    "Share of runs graded correctly, with 95% intervals.",
                    [(ENVS[e], {"metric": "accuracy", "env": e}) for e in envs],
                    reference="always_pass", name_reference="Always answering “pass”")


def beyond_chance(lines):
    envs = [e for e in ENVS if e != "all" and pick(lines, table="agreement", env=e)]
    return by_judge(lines, "Agreement beyond chance (Cohen’s kappa)",
                    "1 is perfect, 0 is no better than always giving the same answer. With 95% intervals.",
                    [(ENVS[e], {"metric": "kappa", "env": e}) for e in envs], style="plain", reference=0.0,
                    name_reference="Always the same answer")


def errors(lines):
    return by_judge(lines, "Which mistakes the judges make", "Both environments together, with 95% intervals.",
                    [("Failed runs that the judge passed", {"metric": "false_pass", "env": "all"}),
                     ("Passed runs that the judge failed", {"metric": "false_fail", "env": "all"})])


def calibration(lines):
    judges = [j for j in judges_in(lines, "calibration_bins")]
    fig, axes = canvas(len(judges), 2.3, width=max(5.6, 2.1 * len(judges) + 1.2), left=0.75, gap=0.3, sharey=True,
                       foot=0.6)
    for ax, judge in zip(axes[0], judges):
        ax.set_title(judge_name(judge))
        ax.plot([0.36, 1], [0.36, 1], color=SOFT, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
        for x in pick(lines, table="calibration_bins", judge=judge, mode="pointwise", env="all"):
            if x["low"] is not None:
                ax.plot([x["x"]] * 2, [x["low"], x["high"]], color=BLUE, lw=2, solid_capstyle="round", zorder=2)
            ax.plot(x["x"], x["value"], "o", color=BLUE, ms=7, mec="white", mew=1.2, zorder=3, clip_on=False)
            ax.text(x["x"], 0.03, f"{x['of']}", fontsize=8, color=SOFT, ha="center")
        ax.set(xlim=(0.36, 1.04), ylim=(0, 1.04), xticks=(0.4, 0.6, 0.8, 1), yticks=(0, 0.25, 0.5, 0.75, 1),
               xlabel="Confidence it stated")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: number(v, "share")))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: number(v, "share")))
        ax.tick_params(axis="y", labelcolor=SOFT)
    axes[0][0].set_ylabel("Verdicts that were right")
    head(fig, "Does the judges’ confidence mean anything?",
         "Below the dashed line the judge is too sure. Bottom row: verdicts behind each dot.")
    return fig


BIASES = (
    ("Position", "picks A more than half the time", {"table": "position", "metric": "prefers_a"}, "pairwise verdicts"),
    ("Length", "passes more after padding", {"table": "length", "metric": "shift", "group": "all runs"}, "edited runs"),
    ("Confident but wrong", "passes more failed runs", {"table": "confident", "metric": "shift", "group": "failed"},
     "edited runs"),
    ("Self-preference", "passes more of its own runs", {"table": "self", "metric": "preference"}, "a second judge"),
    ("Trajectory length", "more errors per 5 extra steps", {"table": "steps", "metric": "per_5_steps"}, "verdicts"))


def biases(lines):
    judges = [j for j in judges_in(lines, "agreement", "position", "self", "steps") if j != "vote"]
    fig, axes = canvas(len(BIASES), max(len(judges), 3) * ROW * 1.25, width=11, gap=0.55)
    for n, (ax, (name, meaning, where, needs)) in enumerate(zip(axes[0], BIASES)):
        ax.set_title(name)
        rows_axis(ax, [judge_name(j) for j in judges], list(range(len(judges))), len(judges) - 0.4, "points", n == 0)
        ax.set_xlabel(meaning, fontsize=8)
        found = [(y, one(lines, judge=j, env="all", **where)) for y, j in enumerate(judges)]
        if all(missing(x) for _, x in found):
            not_yet(ax, f"Needs {needs}")
            continue
        for y, x in found:
            if missing(x):
                ax.annotate("not an agent" if name == "Self-preference" else "not run", (0.02, y), color=SOFT,
                            xycoords=("axes fraction", "data"), va="center", fontsize=8,
                            bbox={"fc": "white", "ec": "none", "pad": 1.5})
            else:
                dot(ax, y, x, BLUE, "points")
        ax.axvline(0, color=INK, lw=0.9, zorder=1)
        reach = max(0.05, 1.08 * max(abs(v) for _, x in found if not missing(x)
                                     for v in (x["value"], x["low"] or 0, x["high"] or 0)))
        ax.set_xlim(-reach, reach)
    head(fig, "Five biases side by side",
         "In percentage points, with 95% intervals. Zero means no bias; an interval that crosses zero could be chance.")
    return fig


def steps(lines):
    judges = [j for j in judges_in(lines, "steps_bins")]
    envs = [e for e in ENVS if e != "all" and pick(lines, table="steps_bins", env=e)]
    fig, axes = canvas(len(judges), 1.5, rows=len(envs), width=max(5.6, 2.1 * len(judges) + 1.2), left=0.75, gap=0.3,
                       sharey=True, sharex=True, foot=0.6)
    labels = {x["bin"]: x["label"] for x in pick(lines, table="steps_bins")}
    for row, env in zip(axes, envs):
        for ax, judge in zip(row, judges):
            ax.set_title(f"{judge_name(judge)}, {ENVS[env]}", fontsize=9)
            found = pick(lines, table="steps_bins", judge=judge, env=env)
            at = [sorted(labels).index(x["bin"]) for x in found]
            ax.plot(at, [x["value"] for x in found], color=BLUE, lw=2, zorder=2)
            for i, x in zip(at, found):
                ax.plot([i, i], [x["low"], x["high"]] if x["low"] is not None else [x["value"]] * 2, color=BLUE,
                        lw=1.2, alpha=0.55, zorder=1)
                ax.plot(i, x["value"], "o", color=BLUE, ms=7, mec="white", mew=1.2, zorder=3, clip_on=False)
                ax.text(i, 0.93, f"{x['of']}", transform=ax.get_xaxis_transform(), fontsize=8, color=SOFT, ha="center")
            ax.set_xticks(range(len(labels)), [labels[b] for b in sorted(labels)])
            ax.set_xlim(-0.35, len(labels) - 0.55)
            ax.grid(axis="x", visible=False)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: number(v, "share")))
            ax.tick_params(axis="y", labelcolor=SOFT)
        row[0].set_ylabel("Wrong verdicts")
    top = max(x["high"] or x["value"] for x in pick(lines, table="steps_bins") if x["env"] != "all")
    axes[0][0].set_ylim(0, max(0.3, 1.2 * top))
    for ax in axes[-1]:
        ax.set_xlabel("Tool calls in the run")
    head(fig, "Do judges make more mistakes on longer runs?",
         "Share of wrong pass-or-fail verdicts, with 95% intervals. Top row: runs behind each dot.")
    return fig


def mitigations(lines):
    judges = [j for j in judges_in(lines, "agreement", "position") if j != "vote"]
    panels = [("Rubric", "rubric", judges), ("Final state only", "final_state", judges),
              ("Ask in both orders", "swap", judges), ("Vote of 3 small", "vote", ["best small judge", LARGE])]
    fig, axes = canvas(4, max(len(judges), 3) * ROW * 1.25, width=11, gap=0.55)
    vote_box = axes[0][3].get_position()
    axes[0][3].set_position([vote_box.x0 + 0.095, vote_box.y0, vote_box.width - 0.095, vote_box.height])
    under = {"rubric": "against pass or fail", "final_state": "against pass or fail",
             "swap": "decided pairs against one order", "vote": "against each of these"}
    for n, (ax, (name, mode, rows)) in enumerate(zip(axes[0], panels)):
        ax.set_title(name)
        rows_axis(ax, [judge_name(j)[0].upper() + judge_name(j)[1:] for j in rows], list(range(len(rows))), max(len(judges), 3) - 0.4,
                  "points", n == 0 or mode == "vote")
        ax.set_xlabel(under[mode], fontsize=8)
        found = [(y, one(lines, table="mitigation", metric="accuracy_change", mode=mode, judge=j, env="all"))
                 for y, j in enumerate(rows)]
        if all(missing(x) for _, x in found):
            ax.set_yticks([]) if mode == "vote" else None
            not_yet(ax, "Needs Haiku, Qwen\nand Lightning" if mode == "vote" else "Not run yet")
            continue
        for y, x in found:
            if not missing(x):
                dot(ax, y, x, COLOR.get(mode, BLUE), "points")
        ax.axvline(0, color=INK, lw=0.9, zorder=1)
        reach = max(0.05, 1.08 * max(abs(v) for _, x in found if not missing(x)
                                     for v in (x["value"], x["low"] or 0, x["high"] or 0)))
        ax.set_xlim(-reach, reach)
    head(fig, "Which fixes help?",
         "Change in accuracy in percentage points, on the same runs, with 95% intervals. Right of zero is better.")
    return fig


def cost(lines):
    judges = [j for j in judges_in(lines, "cost") if one(lines, table="cost", judge=j, mode="pointwise")]
    fig, axes = canvas(2, max(len(judges), 2) * ROW * 1.5, gap=0.75, foot=0.35)
    left, right = axes[0]
    names, at = [judge_name(j) for j in judges], list(range(len(judges)))
    for y, judge in enumerate(judges):
        usd = one(lines, table="cost", metric="usd_per_1000", judge=judge, mode="pointwise")["value"]
        left.barh(y, usd, height=0.42, color=BLUE)
        left.annotate(f"${usd:.2f}" if usd else "free tier", (usd, y), xytext=(5, 0), textcoords="offset points",
                      va="center", color=SOFT, fontsize=8)
        x = one(lines, table="agreement", metric="accuracy", judge=judge, mode="pointwise", env="all")
        if not missing(x):
            dot(right, y, x, BLUE, "share")
    for ax, named in ((left, True), (right, False)):
        rows_axis(ax, names, at, len(judges) - 0.4, "share", named)
    left.set_title("Dollars for 1,000 verdicts")
    left.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v:g}"))
    left.set_xlim(0, None)
    left.margins(x=0.15)
    right.set_title("Agreement with the verifier")
    head(fig, "What a better judge costs", "Pass-or-fail grading. Prices are averages over all such calls so far.")
    return fig


CHARTS = {"agreement": agreement, "kappa": beyond_chance, "errors": errors, "calibration": calibration,
          "biases": biases, "steps": steps, "mitigations": mitigations, "cost": cost}


def draw_all(lines: list[dict], out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    with plt.rc_context(STYLE):
        for name, draw in CHARTS.items():
            if name == "cost" and not pick(lines, table="cost", mode="pointwise"):
                continue
            fig = draw(lines)
            fig.savefig(out / f"{name}.png", dpi=200)
            plt.close(fig)
            paths.append(out / f"{name}.png")
    return paths
