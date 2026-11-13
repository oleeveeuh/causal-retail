"""Estimator behavior on synthetic data with known answers."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats

from hillstrom.stats.estimators import difference_in_means, difference_in_proportions


def test_difference_in_means_known_shift():
    rng = np.random.default_rng(11)
    y_c = rng.normal(5.0, 2.0, size=400)
    y_t = y_c[:200] + 2.0  # exactly +2 relative to paired slice
    res = difference_in_means(y_t, y_c)
    assert res.estimate == pytest.approx(y_t.mean() - y_c.mean())
    var_t, var_c = y_t.var(ddof=1), y_c.var(ddof=1)
    expected_se = np.sqrt(var_t / 200 + var_c / 400)
    assert res.se == pytest.approx(expected_se)


def test_difference_in_means_matches_scipy_welch():
    rng = np.random.default_rng(5)
    y_t = rng.normal(1.0, 3.0, 150)
    y_c = rng.normal(0.0, 1.5, 220)
    res = difference_in_means(y_t, y_c)
    ref = stats.ttest_ind(y_t, y_c, equal_var=False)
    assert res.statistic == pytest.approx(ref.statistic)
    assert res.p_value == pytest.approx(ref.pvalue)
    assert res.df == pytest.approx(ref.df)


def test_difference_in_means_zero_variance_degenerate_interval():
    y_t = np.full(10, 3.0)
    y_c = np.full(12, 1.0)
    res = difference_in_means(y_t, y_c)
    assert res.estimate == pytest.approx(2.0)
    assert res.se == 0.0
    assert res.ci_low == res.ci_high == pytest.approx(2.0)
    assert res.p_value == 0.0


def test_difference_in_means_rejects_tiny_arms():
    with pytest.raises(ValueError):
        difference_in_means(np.array([1.0]), np.array([0.0, 1.0]))


def test_difference_in_proportions_known_rates():
    x_t = np.array([1, 1, 0, 0, 1, 0], dtype=float)      # 0.5
    x_c = np.array([0, 1, 0, 0, 0, 0, 1, 0], dtype=float)  # 0.25
    res = difference_in_proportions(x_t, x_c)
    assert res.estimate == pytest.approx(0.25)
    expected_se = np.sqrt(0.5 * 0.5 / 6 + 0.25 * 0.75 / 8)
    assert res.se == pytest.approx(expected_se)
    # z-based inference with normal df
    z = res.estimate / res.se
    assert res.statistic == pytest.approx(z)
    assert res.p_value == pytest.approx(2 * stats.norm.sf(abs(z)))


def test_difference_in_proportions_requires_binary():
    with pytest.raises(ValueError):
        difference_in_proportions(np.array([0.0, 2.0]), np.array([0.0, 1.0]))


def test_proportions_interval_contains_estimate():
    rng = np.random.default_rng(3)
    x_t = rng.binomial(1, 0.3, 300)
    x_c = rng.binomial(1, 0.25, 300)
    res = difference_in_proportions(x_t, x_c)
    assert res.ci_low < res.estimate < res.ci_high
