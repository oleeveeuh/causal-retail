"""Uplift ranking diagnostics and calibration (ANALYSIS_PLAN.md §18).

Secondary diagnostics only - Qini, AUUC, uplift-at-k, calibration by
predicted-uplift band. Ranking metrics never override unsupported held-out
policy value (§17: "Use Qini, AUUC, and uplift-at-k only as secondary
ranking diagnostics").

Curves use the randomized evaluation data with known propensities: for a
ranking score, the cumulative gain at prefix P is the IPW policy value of the
prefix policy minus the no-email baseline, per customer.
"""

from __future__ import annotations

import numpy as np
from scipy import stats


def cumulative_gain_curve(
    y: np.ndarray, arm: np.ndarray, assignment: np.ndarray, score: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """IPW cumulative gain (per customer) over score-sorted prefixes.

    Returns (fractions, gains) with the full population as the last point.
    """
    order = np.argsort(-score, kind="stable")
    n = y.size
    matched = (arm == assignment).astype(float)
    contrib = np.where(matched == 1, y / (1.0 / 3.0), 0.0)  # IPW summand, e = 1/3
    running = np.cumsum(contrib[order])
    counts = np.arange(1, n + 1)
    gains = running / counts
    return counts / n, gains


def qini_auuc(
    y: np.ndarray,
    arm: np.ndarray,
    assignment: np.ndarray,
    score: np.ndarray,
    uplift_at_fraction: float | None = None,
) -> dict:
    """Qini coefficient, AUUC, and uplift-at-k for one ranking.

    AUUC = mean gain over all prefixes (area under cumulative gain curve,
    normalized). Qini = area between the gain curve and the random-targeting
    straight line between origin and full-population gain. Uplift-at-k is the
    prefix gain at the given fraction (e.g. capacity share).
    """
    y = np.asarray(y, dtype=float)
    arm = np.asarray(arm)
    assignment = np.asarray(assignment)
    fractions, gains = cumulative_gain_curve(y, arm, assignment, score)
    full_gain = gains[-1]
    random_line = full_gain * fractions
    auuc = float(np.trapezoid(gains, fractions))
    qini_area = float(np.trapezoid(gains - random_line, fractions))
    k_gain = None
    if uplift_at_fraction is not None:
        pos = int(np.searchsorted(fractions, uplift_at_fraction))
        pos = min(max(pos, 0), fractions.size - 1)
        k_gain = float(gains[pos])
    return {
        "auuc": auuc,
        "qini_area": qini_area,
        "qini_coefficient": qini_area
        / max(abs(float(np.trapezoid(random_line, fractions))), 1e-12),
        "full_population_gain": float(full_gain),
        "uplift_at_k": k_gain,
        "uplift_at_k_fraction": uplift_at_fraction,
    }


def calibration_by_band(
    y: np.ndarray,
    arm: np.ndarray,
    assignment: np.ndarray,
    predicted_uplift: np.ndarray,
    n_bands: int = 10,
) -> dict:
    """Band customers by predicted uplift (quantile bands); per band compare
    mean predicted uplift vs the observed IPW incremental outcome.

    Observed incremental per band: IPW policy value minus IPW no-email value
    restricted to the band customers (e = 1/3):
        V_band = 3 * sum(y[matched & band]) / n_band
        B_band = 3 * sum(y[arm == 0 & band]) / n_band
        observed = V_band - B_band
    """
    y = np.asarray(y, dtype=float)
    arm = np.asarray(arm)
    assignment = np.asarray(assignment)
    pred = np.asarray(predicted_uplift, dtype=float)
    ranks = np.asarray(_rank_percentiles(pred), dtype=float)
    bands = np.clip(np.floor(n_bands * ranks).astype(int), 0, n_bands - 1)
    rows = []
    for b in range(n_bands):
        mask = bands == b
        n_band = int(mask.sum())
        matched = mask & (arm == assignment) & (arm != 0)
        control_b = mask & (arm == 0)
        if matched.sum() and control_b.sum():
            observed = float(
                3.0 * y[matched].sum() / n_band - 3.0 * y[control_b].sum() / n_band
            )
        else:
            observed = None
        rows.append(
            {
                "band": b,
                "n": n_band,
                "mean_predicted_uplift": float(pred[mask].mean()),
                "observed_incremental": observed,
            }
        )
    preds = [r["mean_predicted_uplift"] for r in rows]
    obs = [r["observed_incremental"] for r in rows]
    valid = [i for i, o in enumerate(obs) if o is not None]
    spearman = (
        float(stats.spearmanr([preds[i] for i in valid], [obs[i] for i in valid]).statistic)
        if len(valid) > 2
        else None
    )
    obs_valid = [o for o in obs if o is not None]
    monotone_pairs = sum(
        1 for i in range(len(obs_valid) - 1) if obs_valid[i + 1] >= obs_valid[i]
    )
    return {
        "n_bands": n_bands,
        "bands": rows,
        "spearman_band_vs_observed": spearman,
        "monotone_adjacent_pairs": f"{monotone_pairs}/{len(valid) - 1}",
        "top_band": rows[-1],
        "bottom_band": rows[0],
    }


def _rank_percentiles(x: np.ndarray) -> np.ndarray:
    """Ties-safe percentiles in [0, 1)."""
    from scipy.stats import rankdata

    return (rankdata(x, method="average") - 1) / x.size
