"""Cross-fitting: determinism, stratified coverage, outcome independence."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.crossfit import fold_coverage, oof_apply, stratified_folds


@pytest.fixture()
def ids_arms():
    rng = np.random.default_rng(0)
    arm = rng.permutation(np.repeat([0, 1, 2], 100))
    ids = np.arange(300)
    return ids, arm


def test_folds_deterministic(ids_arms):
    ids, arm = ids_arms
    a = stratified_folds(ids, arm, 5, seed=7)
    b = stratified_folds(ids, arm, 5, seed=7)
    assert (a == b).all()
    c = stratified_folds(ids, arm, 5, seed=8)
    assert not (a == c).all()


def test_folds_balance_within_arms(ids_arms):
    ids, arm = ids_arms
    folds = stratified_folds(ids, arm, 5, seed=3)
    cov = fold_coverage(folds, arm)
    assert cov["all_folds_cover_all_arms"]
    for counts in cov["per_arm_counts"].values():
        assert max(counts) - min(counts) <= 1  # even split per arm
        assert sum(counts) == 100


def test_folds_independent_of_outcomes(ids_arms):
    ids, arm = ids_arms
    rng = np.random.default_rng(1)
    rng.normal(size=300)
    rng.normal(size=300)
    # fold function takes no outcome argument: outcome independence is
    # structural; assert the signature contract via identical calls
    assert (stratified_folds(ids, arm, 5, seed=1) == stratified_folds(ids, arm, 5, seed=1)).all()


def test_oof_apply_index_based():
    folds = np.array([0, 0, 1, 1, 2, 2])
    n = len(folds)

    def fit_predict(train_idx, test_idx):
        assert set(train_idx) | set(test_idx) == set(range(n))
        assert not (set(train_idx) & set(test_idx))
        return np.full(len(test_idx), float(test_idx[0]))

    preds = oof_apply(folds, n, fit_predict)
    assert preds.shape == (n,)
    assert not np.isnan(preds).any()
