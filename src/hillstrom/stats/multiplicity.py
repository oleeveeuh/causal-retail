"""Holm (step-down) family-wise error-rate correction."""

from __future__ import annotations

import numpy as np


def holm(pvalues: np.ndarray | list[float]) -> np.ndarray:
    """Holm-adjusted p-values controlling FWER at family level.

    Step-down procedure over ascending p-values: adjusted p_(i) =
    max over j <= i of min(1, (m - j + 1) * p_(j)), with monotonicity
    enforced. Adjusted p-values can be compared directly to alpha.
    Order of the output matches the order of the input. Accepts a 1-D
    family or a 2-D array of independent families (rows), operating on
    the last axis.
    """
    p = np.asarray(pvalues, dtype=float)
    if p.size == 0 or p.ndim not in (1, 2):
        raise ValueError("pvalues must be a non-empty 1-D array or 2-D rows")
    if np.isnan(p).any() or ((p < 0) | (p > 1)).any():
        raise ValueError("pvalues must lie in [0, 1]")
    m = p.shape[-1]
    order = np.argsort(p, axis=-1, kind="stable")
    ranked = np.take_along_axis(p, order, axis=-1)
    multipliers = m - np.arange(m)
    adjusted_ranked = np.minimum(1.0, multipliers * ranked)
    adjusted_ranked = np.maximum.accumulate(adjusted_ranked, axis=-1)  # monotone
    adjusted = np.empty_like(adjusted_ranked)
    np.put_along_axis(adjusted, order, adjusted_ranked, axis=-1)
    return adjusted


def holm_rejections(pvalues: np.ndarray | list[float], alpha: float = 0.05) -> np.ndarray:
    """Boolean rejection decisions from the Holm step-down procedure."""
    return holm(pvalues) <= alpha
