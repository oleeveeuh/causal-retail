"""SMD behavior and CI helper correctness."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from hillstrom.stats.ci import (
    normal_interval,
    percentile_interval,
    welch_interval,
    wilson_interval,
)
from hillstrom.stats.smd import smd_table, standardized_mean_difference


def test_smd_zero_for_identical_distributions():
    rng = np.random.default_rng(0)
    x = rng.normal(size=500)
    assert standardized_mean_difference(x, x) == pytest.approx(0.0, abs=1e-12)


def test_smd_known_shift():
    rng = np.random.default_rng(1)
    x_c = rng.normal(0.0, 1.0, 10000)
    x_t = rng.normal(1.0, 1.0, 10000)
    assert standardized_mean_difference(x_t, x_c) == pytest.approx(1.0, abs=0.05)
    assert standardized_mean_difference(x_c, x_t) == pytest.approx(-1.0, abs=0.05)


def test_smd_constant_inputs():
    assert standardized_mean_difference(np.zeros(5), np.zeros(5)) == 0.0


def test_smd_table_structure():
    rng = np.random.default_rng(2)
    n = 60
    df = pd.DataFrame(
        {
            "x1": rng.normal(size=n),
            "x2": rng.binomial(1, 0.5, n).astype(float),
            "arm": np.repeat(["Mens E-Mail", "Womens E-Mail", "No E-Mail"], 20),
        }
    )
    table = smd_table(df, ["x1", "x2"], "arm", "No E-Mail")
    assert len(table) == 4  # 2 covariates x 2 non-control arms
    assert set(table.arm) == {"Mens E-Mail", "Womens E-Mail"}
    assert "No E-Mail" not in set(table.arm)
    assert (table.n_control == 20).all()


def test_welch_interval_matches_closed_form():
    lo, hi, df = welch_interval(2.0, 0.0, 4.0, 1.0, 50, 80, alpha=0.05)
    se2 = 4.0 / 50 + 1.0 / 80
    w_df = se2**2 / ((4.0 / 50) ** 2 / 49 + (1.0 / 80) ** 2 / 79)
    half = stats.t.ppf(0.975, w_df) * np.sqrt(se2)
    assert lo == pytest.approx(2.0 - half)
    assert hi == pytest.approx(2.0 + half)
    assert df == pytest.approx(w_df)


def test_wilson_known_bounds():
    lo, hi = wilson_interval(0, 10)
    assert lo == 0.0
    z2 = stats.norm.ppf(0.975) ** 2
    assert hi == pytest.approx((z2 / 10) / (1 + z2 / 10))
    lo1, hi1 = wilson_interval(10, 10)
    assert hi1 == 1.0 and 0.5 < lo1 < 1.0
    lo2, hi2 = wilson_interval(7, 100)
    assert 0 < lo2 < 0.07 < 0.1 < hi2 < 0.2


def test_wilson_rejects_bad_n():
    with pytest.raises(ValueError):
        wilson_interval(3, 0)


def test_percentile_interval_bounds():
    samples = np.arange(1001)  # 0..1000
    lo, hi = percentile_interval(samples, alpha=0.05)
    assert lo == pytest.approx(np.percentile(samples, 2.5))
    assert hi == pytest.approx(np.percentile(samples, 97.5))
    with pytest.raises(ValueError):
        percentile_interval(np.array([]))


def test_normal_interval():
    lo, hi = normal_interval(1.0, 0.1)
    assert lo == pytest.approx(1.0 - 1.959963984540054 * 0.1)
    assert hi == pytest.approx(1.0 + 1.959963984540054 * 0.1)
