"""Holm correction against known examples and FWER control."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.stats.multiplicity import holm, holm_rejections


def test_holm_textbook_example():
    # m=3, p = [0.01, 0.04, 0.03]; step-down multipliers 3, 2, 1 with cummax
    adjusted = holm([0.01, 0.04, 0.03])
    assert adjusted == pytest.approx([0.03, 0.06, 0.06])
    assert holm_rejections([0.01, 0.04, 0.03], alpha=0.05).tolist() == [True, False, False]


def test_holm_all_null_uses_family_size():
    p = [0.2, 0.9]
    assert holm(p) == pytest.approx([0.4, 0.9])


def test_holm_monotone_in_input_p():
    rng = np.random.default_rng(0)
    p = np.sort(rng.uniform(size=12))
    adjusted = holm(p)
    assert (np.diff(adjusted) >= -1e-12).all()
    assert (adjusted >= p - 1e-12).all()
    assert (adjusted <= 1.0).all()


def test_holm_preserves_input_order():
    p = [0.5, 0.001, 0.02]
    adjusted = holm(p)
    assert adjusted[1] <= adjusted[2] <= adjusted[0]
    assert np.argsort(p).tolist() == np.argsort(adjusted).tolist()


def test_holm_simulated_fwer_at_or_below_alpha():
    """Under all-null independent p-values, Holm rejects a true null at most
    alpha of the time (guarantee; simulation sanity-checks the code path)."""
    rng = np.random.default_rng(42)
    sims, m, alpha = 4000, 5, 0.05
    p = rng.uniform(size=(sims, m))
    rejections = (holm(p) <= alpha).any(axis=1)
    assert rejections.mean() <= alpha + 0.01  # binomial slack for 4000 sims


def test_holm_rejects_bad_input():
    with pytest.raises(ValueError):
        holm([0.1, 1.5])
    with pytest.raises(ValueError):
        holm([0.1, np.nan])


def test_holm_boundary_adjusted_equals_one():
    assert holm([1.0, 1.0]) == pytest.approx([1.0, 1.0])
