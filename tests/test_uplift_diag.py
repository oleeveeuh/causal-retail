"""Uplift ranking diagnostics and calibration on synthetic data."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.uplift_diag import calibration_by_band, cumulative_gain_curve, qini_auuc


def make_ranked_world(n=6000, seed=0):
    """Customers with heterogeneous uplift on arm 1; randomized 1/3 arms.
    The evaluated policy sends Mens Email (arm 1) to everyone."""
    rng = np.random.default_rng(seed)
    arm = rng.integers(0, 3, n)
    x = rng.uniform(0, 1, n)
    true_uplift = 4.0 * x  # strong monotone heterogeneity (arm 1 vs control)
    y = 2.0 + true_uplift * (arm == 1) + rng.normal(0, 1, n)
    assignment = np.ones(n, dtype=int)  # policy: arm 1 for everyone
    return y, arm, assignment, x, true_uplift


def test_gain_curve_endpoints():
    y, arm, assignment, x, _ = make_ranked_world()
    frac, gains = cumulative_gain_curve(y, arm, assignment, x)
    assert frac[-1] == 1.0
    # IPW value of arm-1-for-everyone = E[y | arm 1] = 2 + 4*E[x] = 4
    assert gains[-1] == pytest.approx(4.0, abs=0.15)
    assert (np.diff(frac) > 0).all()


def test_qini_positive_for_true_ranking_near_zero_for_noise():
    y, arm, assignment, x, _ = make_ranked_world()
    good = qini_auuc(y, arm, assignment, x, uplift_at_fraction=0.5)
    noise = qini_auuc(y, arm, assignment, np.random.default_rng(1).random(y.size))
    assert good["qini_area"] > 0
    assert good["uplift_at_k"] > 2.0  # top half enriches treated responders
    assert abs(noise["qini_area"]) < good["qini_area"]


def test_calibration_monotone_for_perfect_signal():
    y, arm, assignment, x, _ = make_ranked_world()
    cal = calibration_by_band(y, arm, assignment, x, n_bands=10)
    assert cal["n_bands"] == 10
    assert sum(b["n"] for b in cal["bands"]) == y.size
    observed = [b["observed_incremental"] for b in cal["bands"]]
    assert all(o is not None for o in observed)
    # strong signal: spearman between predicted and observed should be high
    assert cal["spearman_band_vs_observed"] > 0.8
    # predicted uplift increases with band by construction
    preds = [b["mean_predicted_uplift"] for b in cal["bands"]]
    assert preds == sorted(preds)


def test_calibration_flat_signal_low_correlation():
    rng = np.random.default_rng(2)
    n = 4000
    arm = rng.integers(0, 3, n)
    y = rng.normal(2, 1, n)  # no heterogeneity at all
    assignment = np.where(arm == 0, 0, 1)
    x = rng.uniform(size=n)
    cal = calibration_by_band(y, arm, assignment, x, n_bands=10)
    assert abs(cal["spearman_band_vs_observed"]) < 0.9  # noise-driven
