"""T/X learners on synthetic data with known heterogeneous effects."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.learners import TLearner, XLearner, fit_model


def make_hetero(n_per_arm=600, seed=0):
    """tau(x) = 2 + 0.5 * z1 (only arm 1 treated relative to control)."""
    rng = np.random.default_rng(seed)
    n = n_per_arm * 3
    arm = np.repeat([0, 1, 2], n_per_arm)
    z1 = rng.normal(size=n)
    z2 = rng.normal(size=n)
    y = 10.0 + 3.0 * z2 + (2.0 + 0.5 * z1) * (arm == 1) + 0.5 * (arm == 2) + rng.normal(0, 1, n)
    X = np.column_stack([z1, z2])
    return X, y, arm


def test_t_learner_ranks_by_heterogeneous_effect():
    X, y, arm = make_hetero()
    model = TLearner(seed=1).fit(X, y, arm)
    eff = model.effect(X)
    assert set(eff) == {1, 2}
    tau1 = eff[1]
    # predicted effect should correlate strongly with the true tau = 2 + 0.5 z1
    true_tau = 2.0 + 0.5 * X[:, 0]
    corr = np.corrcoef(tau1, true_tau)[0, 1]
    assert corr > 0.5
    # womens effect ~ constant 0.5
    assert np.mean(eff[2]) == pytest.approx(0.5, abs=0.4)


def test_x_learner_recovers_mean_effect_sign():
    X, y, arm = make_hetero()
    model = XLearner(seed=2).fit(X, y, arm)
    eff = model.effect(X)
    assert np.mean(eff[1]) == pytest.approx(2.0, abs=0.8)
    assert np.mean(eff[2]) == pytest.approx(0.5, abs=0.8)


def test_fit_model_dispatch():
    X, y, arm = make_hetero(n_per_arm=100)
    for name in ("t_learner", "x_learner"):
        model = fit_model(name, X, y, arm, seed=3)
        eff = model.effect(X)
        assert 1 in eff and 2 in eff
    with pytest.raises(ValueError):
        fit_model("causal_forest", X, y, arm, seed=3)
