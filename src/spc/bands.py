"""Averages over repeated runs, and how far to trust them."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache

CONFIDENCE = 0.95


@dataclass(frozen=True, slots=True)
class Band:
    """The average of some values, and the range that probably holds the true average.

    `low` to `high` is Student's t interval: made this way, 95% of such ranges hold the average that
    endless runs would give. It is about the average, and says little about where one run may
    fall; `spread`, `smallest` and `largest` are for that.
    """

    runs: int
    mean: float
    low: float | None  # None when there is only one value, which says nothing about the spread
    high: float | None
    spread: float | None  # the standard deviation between runs
    smallest: int
    largest: int


def band(values: Sequence[int]) -> Band:
    runs = len(values)
    mean = math.fsum(values) / runs
    low = high = spread = None
    if runs > 1:
        spread = math.sqrt(math.fsum((v - mean) ** 2 for v in values) / (runs - 1))
        reach = t_limit(runs - 1) * spread / math.sqrt(runs)
        low, high = mean - reach, mean + reach
    return Band(runs, mean, low, high, spread, min(values), max(values))


@cache
def t_limit(freedom: int, confidence: float = CONFIDENCE) -> float:
    """The t that Student's distribution stays within, either side of 0, with this confidence."""
    low, high = 0.0, 1.0
    while _t_within(high, freedom) < confidence:
        high *= 2
    for _ in range(60):
        middle = (low + high) / 2
        if _t_within(middle, freedom) < confidence:
            low = middle
        else:
            high = middle
    return high


def _t_within(t: float, freedom: int) -> float:
    """The chance of falling between -t and t (Abramowitz and Stegun, 26.7.3 and 26.7.4)."""
    angle = math.atan(t / math.sqrt(freedom))
    odd = freedom % 2
    total, term = 0.0, math.cos(angle) if odd else 1.0
    for k in range(1 + odd, freedom, 2):
        total += term
        term *= math.cos(angle) ** 2 * k / (k + 1)
    total *= math.sin(angle)
    return 2 / math.pi * (angle + total) if odd else total
