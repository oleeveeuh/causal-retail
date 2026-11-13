"""MDE and power sanity: closed forms, monotonicity, and MDE->power roundtrip."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import stats

from hillstrom.stats.power import (
    mde_means,
    mde_proportions,
    power_means,
    power_proportions,
)


def test_mde_means_closed_form():
    n_t, n_c, var = 500, 500, 4.0
    expected = (stats.norm.ppf(0.975) + stats.norm.ppf(0.8)) * np.sqrt(var * (1 / n_t + 1 / n_c))
    assert mde_means(var, n_t, n_c) == pytest.approx(expected)


def test_mde_proportions_closed_form():
    n_t, n_c, p = 500, 1500, 0.11
    expected = (stats.norm.ppf(0.975) + stats.norm.ppf(0.9)) * np.sqrt(
        p * (1 - p) * (1 / n_t + 1 / n_c)
    )
    assert mde_proportions(p, n_t, n_c, power=0.9) == pytest.approx(expected)


def test_mde_decreases_with_sample_size():
    mdes = [mde_means(4.0, n, n) for n in (100, 500, 5000, 50000)]
    assert mdes[0] > mdes[1] > mdes[2] > mdes[3] > 0


def test_mde_increases_with_variance_and_power():
    base = mde_means(4.0, 500, 500)
    assert mde_means(8.0, 500, 500) > base
    assert mde_means(4.0, 500, 500, power=0.95) > base
    assert mde_means(4.0, 500, 500, alpha=0.01) > base


def test_power_roundtrip_at_mde():
    """An effect equal to the MDE should be detected with the design's power."""
    var, n_t, n_c, alpha, power = 4.0, 400, 600, 0.05, 0.8
    mde = mde_means(var, n_t, n_c, alpha=alpha, power=power)
    assert float(power_means(mde, var, n_t, n_c, alpha=alpha)) == pytest.approx(power, abs=1e-3)


def test_power_proportions_roundtrip_at_mde():
    p, n_t, n_c, alpha, power = 0.10, 1000, 1000, 0.05, 0.9
    mde = mde_proportions(p, n_t, n_c, alpha=alpha, power=power)
    assert float(power_proportions(mde, p, n_t, n_c, alpha=alpha)) == pytest.approx(
        power, abs=1e-3
    )


def test_power_at_zero_effect_equals_alpha():
    alpha = 0.05
    assert float(power_means(0.0, 1.0, 100, 100, alpha=alpha)) == pytest.approx(alpha, abs=1e-6)
    assert float(power_proportions(0.0, 0.3, 100, 100, alpha=alpha)) == pytest.approx(
        alpha, abs=1e-6
    )


def test_power_monotone_in_effect_and_n():
    powers_n = [power_means(0.5, 4.0, n, n) for n in (100, 400, 2000)]
    assert powers_n[0] < powers_n[1] < powers_n[2] <= 1.0
    assert power_means(0.2, 4.0, 400, 400) < power_means(0.8, 4.0, 400, 400)


def test_mde_rejects_invalid_inputs():
    with pytest.raises(ValueError):
        mde_means(0.0, 10, 10)
    with pytest.raises(ValueError):
        mde_proportions(1.0, 10, 10)
    with pytest.raises(ValueError):
        power_proportions(0.05, 0.0, 10, 10)
