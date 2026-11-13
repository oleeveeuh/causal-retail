"""CUPED-style precision adjustment using a pre-treatment covariate.

Y_cuped = Y - theta * (X - mean(X)) with theta = Cov(Y, X) / Var(X) estimated
on the pooled sample. The adjusted outcome has the same expectation, so
treatment contrasts on Y_cuped estimate the same estimand with (asymptotically)
no more variance. The pre-treatment covariate here is 12-month historical
spend (ANALYSIS_PLAN.md §11).
"""

from __future__ import annotations

import numpy as np


def cuped_theta(y: np.ndarray, x: np.ndarray) -> float:
    """Cov(y, x) / Var(x) on the pooled sample (ddof=1)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    if y.shape != x.shape or y.size < 2:
        raise ValueError("y and x must be same-length arrays with >= 2 rows")
    var_x = x.var(ddof=1)
    if var_x == 0:
        return 0.0
    return float(np.cov(y, x, ddof=1)[0, 1] / var_x)


def cuped_transform(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, float]:
    """Return (Y_cuped, theta); theta = 0 (no-op) when x is constant."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    theta = cuped_theta(y, x)
    if theta == 0.0:
        return y.copy(), 0.0
    return y - theta * (x - x.mean()), theta


def variance_reduction_theoretical(rho: float) -> float:
    """Expected variance reduction of the CUPED estimator: rho^2."""
    return float(rho**2)
