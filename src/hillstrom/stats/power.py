"""Minimum detectable effects and power (normal approximation).

MDE = the two-arm effect the design can detect with probability `power`
using a two-sided test at level `alpha`. Only prospective use is permitted;
ANALYSIS_PLAN.md §10 prohibits retrospective observed power.
"""

from __future__ import annotations

import numpy as np
from scipy import stats


def mde_means(
    variance: float,
    n_treatment: int | np.ndarray,
    n_control: int | np.ndarray,
    alpha: float = 0.05,
    power: float = 0.8,
) -> float | np.ndarray:
    """MDE for a difference in means with common outcome variance `variance`.

    (z_{1-alpha/2} + z_{power}) * sqrt(variance * (1/n_t + 1/n_c)).
    Scalar or vector in n; vector n returns vector MDE.
    """
    if variance <= 0:
        raise ValueError("variance must be positive")
    z_sum = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    se = np.sqrt(variance * (1.0 / np.asarray(n_treatment) + 1.0 / np.asarray(n_control)))
    return z_sum * se


def mde_proportions(
    p_baseline: float,
    n_treatment: int | np.ndarray,
    n_control: int | np.ndarray,
    alpha: float = 0.05,
    power: float = 0.8,
) -> float | np.ndarray:
    """MDE for a difference in proportions given baseline proportion p_baseline
    (assumed equal in both arms under the design hypothesis)."""
    if not 0 < p_baseline < 1:
        raise ValueError("p_baseline must lie strictly inside (0, 1)")
    z_sum = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    se = np.sqrt(
        p_baseline * (1 - p_baseline)
        * (1.0 / np.asarray(n_treatment) + 1.0 / np.asarray(n_control))
    )
    return z_sum * se


def power_means(
    effect: float | np.ndarray,
    variance: float,
    n_treatment: int,
    n_control: int,
    alpha: float = 0.05,
) -> float | np.ndarray:
    """Approximate power of a two-sided difference-in-means test."""
    if variance <= 0:
        raise ValueError("variance must be positive")
    z_crit = stats.norm.ppf(1 - alpha / 2)
    se = np.sqrt(variance * (1.0 / n_treatment + 1.0 / n_control))
    delta = np.abs(effect) / se
    return stats.norm.cdf(delta - z_crit) + stats.norm.cdf(-delta - z_crit)


def power_proportions(
    effect: float | np.ndarray,
    p_baseline: float,
    n_treatment: int,
    n_control: int,
    alpha: float = 0.05,
) -> float | np.ndarray:
    """Approximate power of a two-sided difference-in-proportions test."""
    if not 0 < p_baseline < 1:
        raise ValueError("p_baseline must lie strictly inside (0, 1)")
    z_crit = stats.norm.ppf(1 - alpha / 2)
    se = np.sqrt(
        p_baseline * (1 - p_baseline) * (1.0 / n_treatment + 1.0 / n_control)
    )
    delta = np.abs(effect) / se
    return stats.norm.cdf(delta - z_crit) + stats.norm.cdf(-delta - z_crit)
