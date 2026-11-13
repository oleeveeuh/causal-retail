"""Confidence-interval helpers (Welch t, normal, Wilson, percentile bootstrap)."""

from __future__ import annotations

import numpy as np
from scipy import stats


def welch_interval(
    mean_t: float,
    mean_c: float,
    var_t: float,
    var_c: float,
    n_t: int,
    n_c: int,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Welch (unpooled) two-sample t interval for mean_t - mean_c.

    Returns (low, high, df) with Welch-Satterthwaite degrees of freedom.
    """
    se2 = var_t / n_t + var_c / n_c
    if se2 <= 0:
        return mean_t - mean_c, mean_t - mean_c, float("nan")
    df = (se2**2) / ((var_t / n_t) ** 2 / (n_t - 1) + (var_c / n_c) ** 2 / (n_c - 1))
    est = mean_t - mean_c
    tcrit = float(stats.t.ppf(1 - alpha / 2, df))
    half = tcrit * np.sqrt(se2)
    return float(est - half), float(est + half), float(df)


def normal_interval(est: float, se: float, alpha: float = 0.05) -> tuple[float, float]:
    """Two-sided (1 - alpha) normal (z) interval for est with given SE."""
    z = float(stats.norm.ppf(1 - alpha / 2))
    return float(est - z * se), float(est + z * se)


def wilson_interval(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion k/n.

    Preferred over the Wald interval for small samples or extreme proportions.
    """
    if n <= 0:
        raise ValueError("n must be positive")
    z = float(stats.norm.ppf(1 - alpha / 2))
    z2 = z * z
    p = k / n
    denom = 1 + z2 / n
    center = (p + z2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z2 / (4 * n**2)) / denom
    # exact boundaries for degenerate proportions (floating point gives ~1e-16)
    lo = 0.0 if k == 0 else max(0.0, center - half)
    hi = 1.0 if k == n else min(1.0, center + half)
    return float(lo), float(hi)


def percentile_interval(samples: np.ndarray, alpha: float = 0.05) -> tuple[float, float]:
    """Percentile interval from bootstrap replication statistics."""
    samples = np.asarray(samples, dtype=float)
    if samples.size == 0:
        raise ValueError("no bootstrap samples")
    lo_q, hi_q = 100 * (alpha / 2), 100 * (1 - alpha / 2)
    lo, hi = (float(v) for v in np.percentile(samples, [lo_q, hi_q]))
    return lo, hi
