"""Cross-fitting infrastructure (ANALYSIS_PLAN.md §15).

Fixed, treatment-stratified folds within one dataset (development OR
evaluation), identical across comparable models, deterministic given a seed.
Fold assignment depends only on (customer_id, arm_code, seed) - never on
outcomes - and evaluation folds are built independently of development data.
"""

from __future__ import annotations

import hashlib

import numpy as np


def stratified_folds(
    customer_id: np.ndarray, arm_code: np.ndarray, n_folds: int, seed: int
) -> np.ndarray:
    """Deterministic fold ids in [0, n_folds): per-arm customers ranked by
    md5(customer_id, seed) split evenly across folds (same hashing approach as
    the frozen policy split). Identical inputs always yield identical folds,
    across processes and machines."""
    customer_id = np.asarray(customer_id)
    arm_code = np.asarray(arm_code)
    folds = np.full(customer_id.size, -1, dtype=int)
    for a in np.unique(arm_code):
        pos = np.flatnonzero(arm_code == a)
        keys = np.array(
            [
                int(hashlib.md5(f"{int(cid)}-{seed}".encode()).hexdigest()[:12], 16)
                for cid in customer_id[pos]
            ],
            dtype=np.int64,
        )
        order = pos[np.argsort(keys, kind="stable")]
        folds[order] = np.arange(pos.size) % n_folds
    assert (folds >= 0).all()
    return folds


def oof_apply(folds: np.ndarray, n_rows: int, fit_predict) -> np.ndarray:
    """Out-of-fold predictions: for each fold k, ``fit_predict(train_idx,
    test_idx)`` returns predictions for the held-out rows. Index-based so the
    caller can subset features AND auxiliary arrays (e.g. arm codes) that the
    fold split must not leak."""
    preds = np.full(n_rows, np.nan)
    for k in np.unique(folds):
        train_idx = np.flatnonzero(folds != k)
        test_idx = np.flatnonzero(folds == k)
        preds[test_idx] = fit_predict(train_idx, test_idx)
    assert not np.isnan(preds).any()
    return preds


def fold_coverage(folds: np.ndarray, arm_code: np.ndarray) -> dict:
    """Every fold contains customers from every arm (overlap/coverage check)."""
    coverage = {}
    for a in np.unique(arm_code):
        counts = [int(((folds == k) & (arm_code == a)).sum()) for k in np.unique(folds)]
        coverage[int(a)] = counts
    ok = all(all(c > 0 for c in counts) for counts in coverage.values())
    return {"per_arm_counts": coverage, "all_folds_cover_all_arms": bool(ok)}
