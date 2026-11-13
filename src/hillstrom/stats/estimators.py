"""Difference-in-means and difference-in-proportions estimators."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import stats

from .ci import welch_interval


@dataclass
class ContrastResult:
    """Result of a two-arm contrast with a two-sided (1 - alpha) interval."""

    estimate: float
    se: float
    n_treatment: int
    n_control: int
    ci_low: float
    ci_high: float
    statistic: float
    p_value: float
    df: float
    alpha: float


def difference_in_means(
    y_treatment: np.ndarray, y_control: np.ndarray, alpha: float = 0.05
) -> ContrastResult:
    """Mean(y_treatment) - mean(y_control) with Welch (unpooled) SE and
    Welch-Satterthwaite t interval. Two-sided p-value from the t statistic."""
    y_treatment = np.asarray(y_treatment, dtype=float)
    y_control = np.asarray(y_control, dtype=float)
    n_t, n_c = y_treatment.size, y_control.size
    if n_t < 2 or n_c < 2:
        raise ValueError("need at least 2 observations per arm")
    mean_t, mean_c = y_treatment.mean(), y_control.mean()
    var_t, var_c = y_treatment.var(ddof=1), y_control.var(ddof=1)
    est = mean_t - mean_c
    se = float(np.sqrt(var_t / n_t + var_c / n_c))
    lo, hi, df = welch_interval(mean_t, mean_c, var_t, var_c, n_t, n_c, alpha)
    if se == 0.0:
        # Degenerate interval; the "statistic" is infinite unless est is 0 too.
        t_stat = np.inf * np.sign(est) if est != 0 else 0.0
        p = 0.0 if est != 0 else 1.0
        return ContrastResult(est, 0.0, n_t, n_c, lo, hi, float(t_stat), p, float("nan"), alpha)
    t_stat = est / se
    p = float(2 * stats.t.sf(abs(t_stat), df))
    return ContrastResult(est, se, n_t, n_c, lo, hi, float(t_stat), p, float(df), alpha)


def difference_in_proportions(
    x_treatment: np.ndarray, x_control: np.ndarray, alpha: float = 0.05
) -> ContrastResult:
    """Proportion(x_treatment) - Proportion(x_control) for binary inputs.

    Uses the unpooled (Wald) standard error, which is the correct SE for the
    contrast itself; the pooled SE is only appropriate for the null hypothesis
    p_t = p_c and is deliberately not used for interval construction.
    """
    x_treatment = np.asarray(x_treatment, dtype=float)
    x_control = np.asarray(x_control, dtype=float)
    for arr, name in ((x_treatment, "x_treatment"), (x_control, "x_control")):
        if not np.isin(arr, [0.0, 1.0]).all():
            raise ValueError(f"{name} must be binary (0/1)")
    n_t, n_c = x_treatment.size, x_control.size
    if n_t < 2 or n_c < 2:
        raise ValueError("need at least 2 observations per arm")
    p_t, p_c = x_treatment.mean(), x_control.mean()
    est = p_t - p_c
    se = float(
        np.sqrt(p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c)
    )
    z = stats.norm.ppf(1 - alpha / 2)
    lo, hi = est - z * se, est + z * se
    t_stat = est / se if se > 0 else 0.0
    p = float(2 * stats.norm.sf(abs(t_stat)))
    return ContrastResult(
        est, se, n_t, n_c, float(lo), float(hi), float(t_stat), p, float("inf"), alpha
    )
