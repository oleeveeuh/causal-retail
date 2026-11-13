"""Policy definitions and capacity assignment."""

from __future__ import annotations

import numpy as np

from hillstrom import policies as pol


def test_assign_under_capacity_exact_count():
    n = 100
    priority = np.linspace(0, 1, n)
    arm = np.ones(n, dtype=int)
    for cap in (0, 10, 15, 100, 200):
        asg = pol.assign_under_capacity(priority, arm, cap)
        treated = int((asg != 0).sum())
        assert treated == min(cap, n)
    # the treated must be exactly the top-priority customers
    asg = pol.assign_under_capacity(priority, arm, 15)
    assert asg[priority < 0.85].sum() == 0
    assert asg[priority >= 0.85].sum() == 15


def test_assign_under_capacity_nonfinite_never_treated():
    priority = np.array([np.inf, 1.0, -np.inf, 2.0, np.nan, 0.5])
    arm = np.array([1, 1, 1, 1, 1, 1])
    asg = pol.assign_under_capacity(priority, arm, 3)
    assert (asg[2] == 0) and (asg[4] == 0)  # -inf and nan not eligible
    assert (asg[[0, 1, 3, 5]] != 0).sum() == 3  # capacity respected among finite


def test_business_rule_conditions():
    mens = np.array([1, 1, 0, 0, 1, 0])
    womens = np.array([0, 1, 1, 1, 0, 1])
    history = np.array([300.0, 150.0, 500.0, 100.0, 250.0, 900.0])
    priority, arm = pol.business_rule_priority(mens, womens, history)
    # mens rule: mens=1 and history>=200 -> arms 0,4
    assert arm[0] == 1 and arm[4] == 1
    assert arm[1] == 0  # mens=1 but history<200
    # womens rule: mens=0, womens=1, history>=200 -> arms 2,5
    assert arm[2] == 2 and arm[5] == 2
    assert arm[3] == 0  # womens=1 but history<100<200
    assert priority[2] == 500.0 and priority[5] == 900.0  # ranked by history
    assert priority[1] == -np.inf


def test_build_policy_assignments_capacity_and_defaults():
    n = 200
    rng = np.random.default_rng(2)
    tau = {
        1: rng.normal(0.2, 0.5, n),
        2: rng.normal(0.1, 0.5, n),
        "t_learner": {1: rng.normal(0.3, 0.6, n), 2: rng.normal(0.05, 0.6, n)},
        "x_learner": {1: rng.normal(0.0, 0.6, n), 2: rng.normal(0.25, 0.6, n)},
    }
    mens = (rng.random(n) < 0.55).astype(int)
    womens = np.where(mens == 0, 1, (rng.random(n) < 0.45).astype(int))
    history = rng.uniform(30, 1000, n)
    asg = pol.build_policy_assignments(tau, mens, womens, history, 1, capacity=32)
    for name in pol.POLICY_NAMES:
        treated = int((asg[name] != 0).sum())
        if name == "no_email":
            assert treated == 0, name
        else:
            assert treated == 32, name  # capacity binds for every real policy
    assert (asg["no_email"] == 0).all()
    assert (asg["mens_all"] == 1).sum() == 32
    assert (asg["womens_all"] == 2).sum() == 32
    assert (asg["best_uniform"] == 1).sum() == 32  # best_uniform_arm=1
    # learner policies may assign 0, 1, or 2 but respect capacity
    assert set(np.unique(asg["t_learner"])) <= {0, 1, 2}


def test_learner_policies_exclude_negative_uplift():
    """Customers with both taus <= 0 are never prioritized by learner policies."""
    n = 50
    tau = {
        1: np.zeros(n),
        2: np.zeros(n),
        "t_learner": {1: -np.abs(np.arange(n, dtype=float)), 2: -np.abs(np.arange(n)) - 1},
        "x_learner": {1: -np.ones(n), 2: -np.ones(n)},
    }
    asg = pol.build_policy_assignments(
        tau, np.ones(n), np.zeros(n), np.full(n, 100.0), 1, capacity=10
    )
    assert (asg["t_learner"] == 0).all()
    assert (asg["x_learner"] == 0).all()


def test_assignments_deterministic():
    n = 120
    rng = np.random.default_rng(5)
    tau = {1: rng.normal(0, 1, n), 2: rng.normal(0, 1, n),
           "t_learner": {1: rng.normal(0, 1, n), 2: rng.normal(0, 1, n)},
           "x_learner": {1: rng.normal(0, 1, n), 2: rng.normal(0, 1, n)}}
    kwargs = (tau, np.ones(n), np.zeros(n), np.full(n, 300.0), 1, 20)
    a = pol.build_policy_assignments(*kwargs)
    b = pol.build_policy_assignments(*kwargs)
    assert all((a[k] == b[k]).all() for k in a)
