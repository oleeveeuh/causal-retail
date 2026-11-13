"""Held-out off-policy evaluation (ANALYSIS_PLAN.md §17).

Known randomized propensities e(a) = 1/3 for all arms. Policy value
V(pi) = E[Y(pi(X))] estimated by IPW and by cross-fitted DR/AIPW on the
untouched evaluation set. Customer-level stratified bootstrap intervals.
Effective sample size is the Kish ESS of the policy-matching weights.
"""

from __future__ import annotations

import numpy as np

PROPENSITY = {0: 1.0 / 3.0, 1: 1.0 / 3.0, 2: 1.0 / 3.0}


def ipw_value(y: np.ndarray, arm: np.ndarray, assignment: np.ndarray) -> float:
    """(1/n) * sum_i 1{T_i = pi(x_i)} * Y_i / e(T_i)."""
    y = np.asarray(y, dtype=float)
    arm = np.asarray(arm)
    assignment = np.asarray(assignment)
    matched = arm == assignment
    e = np.array([PROPENSITY[a] for a in arm])  # known propensities, all rows
    return float(np.mean(np.where(matched, y / np.maximum(e, 1e-9), 0.0)))


def kish_ess(arm: np.ndarray, assignment: np.ndarray) -> float:
    """Kish effective sample size of the matching weights."""
    arm = np.asarray(arm)
    assignment = np.asarray(assignment)
    matched = (arm == assignment).astype(float)
    e = np.array([PROPENSITY[a] for a in arm])
    w = matched / np.maximum(e, 1e-9)
    denom = np.sum(w**2)
    return float(w.sum() ** 2 / denom) if denom > 0 else 0.0


def dr_value(
    y: np.ndarray,
    arm: np.ndarray,
    assignment: np.ndarray,
    mu_by_arm: dict[int, np.ndarray],
) -> float:
    """AIPW: mean of mu_pi(x) + 1{T = pi}(Y - mu_T(x)) / e(T), with mu
    cross-fitted nuisance predictions (per arm) supplied by the caller."""
    y = np.asarray(y, dtype=float)
    arm = np.asarray(arm)
    assignment = np.asarray(assignment)
    mu_stack = np.stack([mu_by_arm[0], mu_by_arm[1], mu_by_arm[2]], axis=1)
    mu_pi = mu_stack[np.arange(y.size), assignment]
    matched = arm == assignment
    e = np.array([PROPENSITY[a] for a in arm])
    correction = np.where(
        matched, (y - mu_stack[np.arange(y.size), arm]) / np.maximum(e, 1e-9), 0.0
    )
    return float(np.mean(mu_pi + correction))


def allocation_summary(assignment: np.ndarray, capacity: int) -> dict:
    counts = {int(a): int((assignment == a).sum()) for a in (0, 1, 2)}
    treated = counts[1] + counts[2]
    return {
        "assignment_counts": counts,
        "treated": treated,
        "capacity": capacity,
        "capacity_utilization": treated / capacity,
        "treated_share": treated / assignment.size,
        "mens_share_of_treated": counts[1] / treated if treated else None,
    }


def bootstrap_policy_values(
    arm: np.ndarray,
    assignments: dict[str, np.ndarray],
    estimators: dict,
    n_rep: int,
    seed: int,
    alpha: float = 0.05,
) -> dict[str, dict[str, tuple[float, float]]]:
    """Percentile intervals for each policy/estimator.

    ``estimators`` maps estimator name -> fn(idx, arm_b, assignment_b) so DR
    closures can subset their full-length nuisance arrays with ``idx``.
    Resampling is customer-level within arms (stratified), seeded.
    """
    from .stats.resampling import bootstrap_indices_by_arm

    out: dict[str, dict[str, tuple[float, float]]] = {}
    stats_by_key: dict[tuple[str, str], list[float]] = {}
    for idx in bootstrap_indices_by_arm(arm, n_rep, seed):
        arm_b = arm[idx]
        for name, assign in assignments.items():
            a_b = assign[idx]
            for est_name, fn in estimators.items():
                stats_by_key.setdefault((name, est_name), []).append(
                    float(fn(idx, arm_b, a_b))
                )
    for (name, est_name), vals in stats_by_key.items():
        lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
        out.setdefault(name, {})[est_name] = (float(lo), float(hi))
    return out
