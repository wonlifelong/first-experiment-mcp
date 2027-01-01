"""Local helpers for a single lot or testing unit. No inference."""

import itertools
from math import isfinite


def germination(total: int, days: list[float], counts: list[int], *, cumulative: bool):
    """Counts are events at each day or running totals, as explicitly specified."""
    if (
        type(total) is not int
        or total < 1
        or type(cumulative) is not bool
        or not days
        or len(days) != len(counts)
    ):
        raise ValueError("Require denominator and matched series")
    if any(not isfinite(t) or t < 0 for t in days) or any(
        b <= a for a, b in itertools.pairwise(days)
    ):
        raise ValueError("Require increasing observation days")
    if any(type(v) is not int or v < 0 for v in counts):
        raise ValueError("Require nonnegative integer counts")
    events = (
        [v - prev for v, prev in zip(counts, [0] + counts)] if cumulative else counts
    )
    n = sum(events)
    if min(events) < 0 or n > total:
        raise ValueError("Inconsistent event counts")
    return {
        "germinated": n,
        "tested": total,
        "proportion": n / total,
        "percent": 100 * n / total,
        "mean_days_among_germinants": sum(t * k for t, k in zip(days, events)) / n
        if n
        else None,
    }


def moisture_wet_percent(fresh_g: float, dry_g: float):
    if not isfinite(fresh_g) or not 0 <= dry_g <= fresh_g or fresh_g <= 0:
        raise ValueError("Invalid net masses")
    return 100 * (fresh_g - dry_g) / fresh_g


def hundred_seed_g(net_g: float, n: int):
    if not isfinite(net_g) or net_g <= 0 or type(n) is not int or n <= 0:
        raise ValueError("Invalid mass or count")
    return 100 * net_g / n
