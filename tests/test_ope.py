"""Off-policy evaluation: IPW/DR unbiasedness, ESS, allocation, bootstrap."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.ope import (
    allocation_summary,
    bootstrap_policy_values,
    dr_value,
    ipw_value,
    kish_ess,
)


def make_rct(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    arm = rng.integers(0, 3, n)  # 1/3 each
    x = rng.uniform(0, 10, n)
    # policy: treat with arm 1 if x > 5 else arm 2
    assignment = np.where(x > 5, 1, 2)
    # arm means: mu0=4, mu1=6, mu2=5 (x-shifted noise), so true value = 6*P(x>5)+5*P(x<=5) = 5.5
    y = 4.0 * (arm == 0) + 6.0 * (arm == 1) + 5.0 * (arm == 2) + rng.normal(0, 2, n)
    mu = {0: np.full(n, 4.0), 1: np.full(n, 6.0), 2: np.full(n, 5.0)}
    return y, arm, assignment, mu


def test_ipw_unbiased_for_known_policy_value():
    for seed in (1, 2, 3):
        y, arm, assignment, _ = make_rct(n=20000, seed=seed)
        est = ipw_value(y, arm, assignment)
        assert est == pytest.approx(5.5, abs=0.15)


def test_dr_unbiased_with_oracle_mu():
    y, arm, assignment, mu = make_rct(n=20000, seed=4)
    est = dr_value(y, arm, assignment, mu)
    assert est == pytest.approx(5.5, abs=0.1)


def test_kish_ess_full_match_equals_n():
    n = 900
    arm = np.random.default_rng(5).integers(0, 3, n)
    assignment = arm.copy()  # everyone matched
    assert kish_ess(arm, assignment) == pytest.approx(n, rel=1e-6)


def test_kish_ess_third_match():
    n = 9000
    arm = np.random.default_rng(6).integers(0, 3, n)
    assignment = np.full(n, 1)  # ~1/3 matched
    ess = kish_ess(arm, assignment)
    assert 0.2 * n < ess < 0.45 * n  # ~n/3 with mild variance


def test_allocation_summary():
    asg = np.array([0, 1, 2, 1, 0, 0, 1, 2, 2, 2])
    s = allocation_summary(asg, capacity=8)
    assert s["assignment_counts"] == {0: 3, 1: 3, 2: 4}
    assert s["treated"] == 7
    assert s["capacity_utilization"] == pytest.approx(7 / 8)
    assert s["treated_share"] == pytest.approx(0.7)
    assert s["mens_share_of_treated"] == pytest.approx(3 / 7)


def test_bootstrap_policy_values_returns_intervals():
    y, arm, assignment, mu = make_rct(n=6000, seed=7)
    estimators = {
        "ipw": lambda idx, arm_b, asg_b: ipw_value(y[idx], arm_b, asg_b),
        "dr": lambda idx, arm_b, asg_b: dr_value(y[idx], arm_b, asg_b,
                                                 {a: mu[a][idx] for a in (0, 1, 2)}),
    }
    out = bootstrap_policy_values(arm, {"policy": assignment}, estimators,
                                  n_rep=100, seed=8)
    lo, hi = out["policy"]["dr"]
    assert lo < 5.5 < hi
    assert lo < hi
