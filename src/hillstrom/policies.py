"""Candidate policies (ANALYSIS_PLAN.md §16) and capacity assignment.

Eight frozen candidates. Each policy maps a customer to one of
{Mens E-Mail, Womens E-Mail, No E-Mail}:

1. ``no_email``      - assign everyone to No E-Mail
2. ``mens_all``      - Mens E-Mail for everyone (subject to capacity: rank by
                        tau_mens, treat the top slice)
3. ``womens_all``    - Womens E-Mail for everyone (same under capacity)
4. ``best_uniform``  - best uniform campaign selected on development data only
5. ``business_rule`` - prespecified simple rule: send Mens to customers with a
                        prior mens purchase AND history >= $200; send Womens to
                        customers with a prior womens purchase, no mens history,
                        and history >= $200; everyone else No E-Mail (under
                        capacity, ranked by rule-implied priority)
6. ``t_learner``     - argmax(tau_mens, tau_womens, 0) ranking
7. ``x_learner``     - argmax(tau_mens, tau_womens, 0) ranking
8. ``causal_forest`` - NOT implemented (documented decision, see learners.py)

Capacity rule (plan §16): treat the top 15.625% of eligible customers
(10,000 of 64,000); everyone else receives No E-Mail.
"""

from __future__ import annotations

import numpy as np

POLICY_NAMES = [
    "no_email",
    "mens_all",
    "womens_all",
    "best_uniform",
    "business_rule",
    "t_learner",
    "x_learner",
]
MENS = "Mens E-Mail"
WOMENS = "Womens E-Mail"
NO_EMAIL = "No E-Mail"


def uniform_priority(policy: str, tau: dict[int, np.ndarray]) -> np.ndarray:
    """Ranking scores for uniform policies (who to treat first when capacity-bound)."""
    if policy == "mens_all" or policy == "best_uniform_mens":
        return tau[1]
    if policy == "womens_all":
        return tau[2]
    raise ValueError(f"not a uniform policy: {policy}")


def business_rule_priority(
    mens: np.ndarray, womens: np.ndarray, history: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Prespecified rule returns (priority, arm_code) for every customer.

    mens/womens are the 0/1 pre-treatment flags. Priority: customers matching
    the rule get a history-based score (higher spend = higher priority);
    non-matching customers get -inf (never treated under capacity).
    """
    priority = np.full(history.shape[0], -np.inf)
    arm = np.zeros(history.shape[0], dtype=int)  # 0 = No E-Mail default
    mens_rule = (mens == 1) & (history >= 200.0)
    womens_rule = (mens == 0) & (womens == 1) & (history >= 200.0)
    priority[mens_rule] = history[mens_rule]
    arm[mens_rule] = 1
    priority[womens_rule] = history[womens_rule]
    arm[womens_rule] = 2
    return priority, arm


def assign_under_capacity(
    priority: np.ndarray, chosen_arm: np.ndarray, capacity: int
) -> np.ndarray:
    """Treat the `capacity` customers with the highest finite priority; all
    others get No E-Mail (0). Ties broken deterministically by index order."""
    priority = np.asarray(priority, dtype=float)
    chosen_arm = np.asarray(chosen_arm, dtype=int)
    eligible = np.flatnonzero(np.isfinite(priority))
    if eligible.size > capacity:
        # stable sort: highest priority first; ties keep original (id) order
        order = eligible[np.argsort(-priority[eligible], kind="stable")]
        treated = order[:capacity]
    else:
        treated = eligible
    assignment = np.zeros(priority.shape[0], dtype=int)
    assignment[treated] = chosen_arm[treated]
    return assignment


def build_policy_assignments(
    tau: dict,
    mens_flag: np.ndarray,
    womens_flag: np.ndarray,
    history: np.ndarray,
    best_uniform_arm: int,
    capacity: int,
) -> dict[str, np.ndarray]:
    """Assignment vector (arm codes) for every candidate policy under capacity.

    ``tau`` carries the learner outputs: tau["t_learner"][arm] and
    tau["x_learner"][arm]. Uniform campaigns under capacity are ranked by the
    prespecified T-learner CATE for that arm (single frozen ranking model,
    documented in the freeze manifest). ``best_uniform_arm``: 1 or 2, selected
    on development data only. Learner policies rank by argmax(tau_mens,
    tau_womens, 0) -- customers whose both taus are negative are never
    prioritized.
    """
    n = history.shape[0]
    out: dict[str, np.ndarray] = {}
    tau_m_uniform = tau.get(1, tau["t_learner"][1])
    tau_w_uniform = tau.get(2, tau["t_learner"][2])
    out["no_email"] = np.zeros(n, dtype=int)
    out["mens_all"] = assign_under_capacity(
        tau_m_uniform, np.ones(n, dtype=int), capacity
    )
    out["womens_all"] = assign_under_capacity(
        tau_w_uniform, np.full(n, 2, dtype=int), capacity
    )
    out["best_uniform"] = assign_under_capacity(
        tau_m_uniform if best_uniform_arm == 1 else tau_w_uniform,
        np.full(n, best_uniform_arm, dtype=int),
        capacity,
    )
    rule_priority, rule_arm = business_rule_priority(mens_flag, womens_flag, history)
    out["business_rule"] = assign_under_capacity(rule_priority, rule_arm, capacity)
    for name in ("t_learner", "x_learner"):
        tau_m, tau_w = tau[name][1], tau[name][2]
        best = np.where(
            np.maximum(tau_m, tau_w) <= 0.0, 0, np.where(tau_m >= tau_w, 1, 2)
        )
        priority = np.where(best == 0, -np.inf, np.maximum(tau_m, tau_w))
        out[name] = assign_under_capacity(priority, best, capacity)
    return out
