"""Regression adjustment and CUPED on synthetic data with known effects."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from hillstrom.stats.cuped import cuped_theta, cuped_transform
from hillstrom.stats.regression import (
    contrast_mens_vs_womens,
    extract_arm_effects,
    fit_ate_regression,
)


def make_rct(n_per_arm=400, spend_effect=(3.0, 1.0), seed=0, rho_x_y=0.0):
    """Synthetic three-arm RCT; spend = base + rho-structured covariate + arm shift."""
    rng = np.random.default_rng(seed)
    n = n_per_arm * 3
    arm = np.repeat([0, 1, 2], n_per_arm)
    history = rng.uniform(30, 3000, n)
    base = rng.normal(8.0, 5.0, n)
    y = base + rho_x_y * (history - history.mean()) / history.std() + (
        spend_effect[0] * (arm == 1) + spend_effect[1] * (arm == 2)
    )
    df = pd.DataFrame(
        {
            "recency": rng.integers(1, 13, n),
            "history": history,
            "mens": rng.integers(0, 2, n),
            "womens": 1,
            "newbie": rng.integers(0, 2, n),
            "channel": rng.choice(["Phone", "Web", "Multichannel"], n),
            "zip_code": rng.choice(["Urban", "Rural", "Surburban"], n),
        }
    )
    # make every customer shop at least one category
    df.loc[df.mens == 0, "womens"] = 1
    return df, arm, y


def test_ancova_recovers_known_ates():
    df, arm, y = make_rct(spend_effect=(3.0, 1.0), seed=1)
    res = fit_ate_regression(y, arm, df)
    eff = extract_arm_effects(res)
    assert eff["mens_vs_control"]["estimate"] == pytest.approx(3.0, abs=0.6)
    assert eff["womens_vs_control"]["estimate"] == pytest.approx(1.0, abs=0.6)
    mw = contrast_mens_vs_womens(res)
    assert mw["estimate"] == pytest.approx(2.0, abs=0.6)


def test_ancova_matches_unadjusted_on_randomized_data():
    """With randomization and a null effect, adjusted and unadjusted agree."""
    df, arm, y = make_rct(spend_effect=(0.0, 0.0), seed=2)
    res = fit_ate_regression(y, arm, df)
    eff = extract_arm_effects(res)
    from hillstrom.stats.estimators import difference_in_means

    raw_m = difference_in_means(y[arm == 1], y[arm == 0])
    raw_w = difference_in_means(y[arm == 2], y[arm == 0])
    assert abs(eff["mens_vs_control"]["estimate"] - raw_m.estimate) < 0.35
    assert abs(eff["womens_vs_control"]["estimate"] - raw_w.estimate) < 0.35
    assert eff["mens_vs_control"]["se"] < raw_m.se * 1.6


def test_ancova_rejects_bad_arm_codes():
    df, arm, y = make_rct(n_per_arm=50)
    with pytest.raises(ValueError):
        fit_ate_regression(y, np.where(arm == 2, 5, arm), df)


def test_cuped_theta_equals_cov_over_var():
    rng = np.random.default_rng(3)
    x = rng.uniform(1, 100, 5000)
    y = 2.0 * x + rng.normal(0, 5, 5000)
    assert cuped_theta(y, x) == pytest.approx(2.0, rel=1e-2)


def test_cuped_preserves_effect_and_reduces_variance():
    rng = np.random.default_rng(4)
    n = 6000
    arm = rng.integers(0, 3, n)
    x = rng.uniform(0, 100, n)
    y = 0.8 * x + rng.normal(0, 10, n) + 5.0 * (arm == 1) + 2.0 * (arm == 2)
    y_adj, theta = cuped_transform(y, x)
    assert theta == pytest.approx(0.8, rel=1e-2)
    # within-arm means shift by theta*(xbar_arm - xbar_pooled); the CONTRAST
    # (the estimand) is what CUPED preserves, up to sampling noise in xbar_arm
    raw_contrast = y[arm == 1].mean() - y[arm == 0].mean()
    adj_contrast = y_adj[arm == 1].mean() - y_adj[arm == 0].mean()
    assert adj_contrast == pytest.approx(raw_contrast, abs=1.0)
    assert adj_contrast == pytest.approx(5.0, abs=1.0)
    # empirical variance reduction close to theoretical rho^2
    rho = float(np.corrcoef(y, x)[0, 1])
    reduction = 1.0 - y_adj.var(ddof=1) / y.var(ddof=1)
    assert reduction == pytest.approx(rho**2, rel=0.05)


def test_cuped_constant_covariate_is_noop():
    y = np.array([1.0, 2.0, 3.0])
    x = np.array([5.0, 5.0, 5.0])
    y_adj, theta = cuped_transform(y, x)
    assert theta == 0.0
    assert (y_adj == y).all()


def test_cuped_theta_rejects_bad_shapes():
    with pytest.raises(ValueError):
        cuped_theta(np.array([1.0, 2.0]), np.array([1.0, 2.0, 3.0]))
