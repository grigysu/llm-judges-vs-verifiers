"""95% intervals that respect how the runs were made.

All agents share the same tasks, so runs of one task are not independent. We therefore draw whole
tasks again and again, within each environment, and look at how much a number moves.

Every number here is a formula of column totals (such as "right" and "all"). That lets us draw
10,000 times with one matrix product, and compares two judges on exactly the same draws.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist

import numpy as np

REPS = 10_000
ENOUGH = 0.95    # share of draws in which a number must exist before we give it an interval
MIN_TASKS = 10   # with fewer tasks the intervals would look far more certain than they are


@dataclass(frozen=True)
class Estimate:
    value: float
    low: float | None = None
    high: float | None = None
    note: str = ""


def ratio(top: np.ndarray, bottom: np.ndarray) -> np.ndarray:
    """Division that gives nan for 0/0, such as a false-pass rate without failed runs."""
    top, bottom = np.asarray(top, float), np.asarray(bottom, float)
    return np.divide(top, bottom, out=np.full(np.broadcast(top, bottom).shape, np.nan), where=bottom != 0)


def kappa(tp, fp, fn, tn) -> np.ndarray:
    """Cohen's kappa: agreement beyond chance. 0 is what always answering "pass" gets.
    Without both passed and failed runs there is nothing to tell apart, so it does not exist."""
    n = np.where(((tp + fn) > 0) & ((fp + tn) > 0), tp + fp + fn + tn, 0)
    seen = ratio(tp + tn, n)
    chance = ratio((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn), n * n)
    return ratio(seen - chance, 1 - chance)


def wilson(hits: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    middle = (hits + z * z / 2) / (n + z * z)
    half = z / (n + z * z) * np.sqrt(hits * (n - hits) / n + z * z / 4)
    return float(max(0, middle - half)), float(min(1, middle + half))


def tail(tasks: int) -> float:
    """The share of draws to cut at each end, in percent: 2.5 for many tasks, less for few.

    Plain percentile intervals are too narrow for few tasks. This is Hesterberg's correction (2015,
    "What teachers should know about the bootstrap"): use the t distribution's wider tails.
    """
    z, df = NormalDist().inv_cdf(0.975), tasks - 1
    t = z + (z**3 + z) / (4 * df) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * df**2)  # t quantile, close for df > 5
    return 100 * NormalDist().cdf(-sqrt(tasks / df) * t)


class Bootstrap:
    def __init__(self, tasks: Sequence[tuple[str, str]], reps: int = REPS, seed: int = 0):
        """`tasks` are the (environment, task id) of the whole experiment."""
        tasks = sorted(set(tasks))
        self.at = {task: i for i, task in enumerate(tasks)}
        self.weights = np.zeros((reps, len(tasks)))
        rng = np.random.default_rng(seed)
        for env in sorted({env for env, _ in tasks}):
            columns = [i for i, task in enumerate(tasks) if task[0] == env]
            n = len(columns)
            self.weights[:, columns] = rng.multinomial(n, np.full(n, 1 / n), size=reps)

    def _totals(self, tasks: Sequence[tuple[str, str]], columns) -> np.ndarray:
        columns = np.asarray(columns, float).reshape(len(tasks), -1)
        totals = np.zeros((len(self.at), columns.shape[1]))
        np.add.at(totals, [self.at[t] for t in tasks], columns)
        return totals

    def estimate(self, tasks, columns, formula: Callable[[np.ndarray], np.ndarray]) -> Estimate:
        """`columns` has one line per run; `formula` turns totals of shape (..., columns) into a number."""
        if not len(tasks):
            return Estimate(float("nan"))
        totals = self._totals(tasks, columns)
        value = float(formula(totals.sum(axis=0)))
        used = int(np.any(totals != 0, axis=1).sum())
        if used < MIN_TASKS:
            return Estimate(value, note=f"only {used} tasks, too few for an interval")
        draws = np.asarray(formula(self.weights @ totals))
        draws = draws[np.isfinite(draws)]
        if not np.isfinite(value) or len(draws) < ENOUGH * len(self.weights):
            return Estimate(value, note="too few runs for an interval")
        low, high = np.percentile(draws, [tail(used), 100 - tail(used)])
        if high - low < 1e-12:
            return Estimate(value, note="the same in every draw, so no interval")
        return Estimate(value, float(low), float(high))

    def rate(self, tasks, hits, among=None) -> Estimate:
        """The share of `hits` among the runs where `among` is true.

        At exactly 0% or 100% drawing again never changes the number, which would look like
        certainty. There we use Wilson's interval and count each task once, which is cautious.
        """
        hits = np.asarray(hits, float)
        among = np.ones(len(hits)) if among is None else np.asarray(among, float)
        result = self.estimate(tasks, np.column_stack([hits * among, among]) if len(hits) else [],
                               lambda t: ratio(t[..., 0], t[..., 1]))
        if result.value in (0, 1):
            n = len({t for t, a in zip(tasks, among) if a})
            low, high = wilson(round(result.value * n), n)
            return Estimate(result.value, low, high, "0% or 100%: Wilson interval, each task counted once")
        return result


def slope(totals: np.ndarray, groups: int) -> np.ndarray:
    """How much y rises per unit of x inside groups, so differences between groups cannot cause it.
    `totals` holds n, x, y, xx, xy for each group."""
    t = totals.reshape(*totals.shape[:-1], groups, 5)
    n, x, y, xx, xy = (t[..., i] for i in range(5))
    return ratio(np.sum(xy - np.nan_to_num(ratio(x * y, n)), axis=-1),
                 np.sum(xx - np.nan_to_num(ratio(x * x, n)), axis=-1))


def slope_columns(x, y, group: Sequence) -> tuple[np.ndarray, int]:
    x, y, names = np.asarray(x, float), np.asarray(y, float), sorted(set(group))
    columns = np.zeros((len(x), len(names), 5))
    for i, g in enumerate(group):
        columns[i, names.index(g)] = 1, x[i], y[i], x[i] ** 2, x[i] * y[i]
    return columns.reshape(len(x), -1), len(names)
