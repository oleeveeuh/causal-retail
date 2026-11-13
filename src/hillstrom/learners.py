"""Candidate CATE models: T-learner and X-learner (ANALYSIS_PLAN.md §14/§16).

Causal forest is deliberately NOT implemented: the prespecified diagnostics
(dev-only omnibus heterogeneity test) found modest, mostly monotone
heterogeneity that T/X learners with a fixed budget cover; adding a forest
would be model proliferation without diagnostic support (decision recorded in
the freeze manifest BEFORE any evaluation data was touched).

Base learner: one fixed GradientBoostingRegressor configuration, identical
across arms and learners (no hyperparameter search). Propensity is the known
randomization probability (1/3), used only by the X-learner combination step.
"""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor

BASE_LEARNER_PARAMS = {
    "n_estimators": 150,
    "learning_rate": 0.05,
    "max_depth": 2,
    "min_samples_leaf": 100,
}


def _make_model(seed: int) -> GradientBoostingRegressor:
    return GradientBoostingRegressor(random_state=seed, **BASE_LEARNER_PARAMS)


class TLearner:
    """Independent outcome model per arm; CATEs are direct differences."""

    def __init__(self, seed: int = 0):
        self.seed = seed
        self.models: dict[int, GradientBoostingRegressor] = {}

    def fit(self, X, y, arm_code) -> TLearner:
        X = np.asarray(X)
        y = np.asarray(y, dtype=float)
        arm_code = np.asarray(arm_code)
        for a in (0, 1, 2):
            model = _make_model(self.seed + a)
            model.fit(X[arm_code == a], y[arm_code == a])
            self.models[a] = model
        return self

    def effect(self, X) -> dict[int, np.ndarray]:
        X = np.asarray(X)
        mu = {a: self.models[a].predict(X) for a in (0, 1, 2)}
        return {1: mu[1] - mu[0], 2: mu[2] - mu[0]}


class XLearner:
    """X-learner per binary sub-problem (Mens vs Control, Womens vs Control):

    tau_tilde_1 = Y_1 - mu_0(X)   imputed on treated
    tau_tilde_0 = mu_1(X) - Y_0   imputed on controls
    combined with the known randomization propensity g = 1/3:
    tau = g * tau_hat_0 + (1 - g) * tau_hat_1
    """

    def __init__(self, seed: int = 0, propensity: float = 1.0 / 3.0):
        self.seed = seed
        self.g = propensity
        self.mu: dict[int, GradientBoostingRegressor] = {}
        self.tau_hat: dict[int, GradientBoostingRegressor] = {}

    def fit(self, X, y, arm_code) -> XLearner:
        X = np.asarray(X)
        y = np.asarray(y, dtype=float)
        arm = np.asarray(arm_code)
        # stage 1: outcome models per arm
        for a in (0, 1, 2):
            mu = _make_model(self.seed + a)
            mu.fit(X[arm == a], y[arm == a])
            self.mu[a] = mu
        mu0, mu1, mu2 = self.mu[0], self.mu[1], self.mu[2]
        # stage 2: imputed effect models per treated arm
        for treated_arm, mu_treated, tau_id in ((1, mu1, 0), (2, mu2, 1)):
            treated = arm == treated_arm
            control = arm == 0
            d_treated = y[treated] - mu0.predict(X[treated])           # Y1 - mu0
            d_control = mu_treated.predict(X[control]) - y[control]    # mu1 - Y0
            tau1 = _make_model(self.seed + 10 + tau_id)
            tau1.fit(X[treated], d_treated)
            tau0 = _make_model(self.seed + 20 + tau_id)
            tau0.fit(X[control], d_control)
            self.tau_hat[treated_arm] = (tau0, tau1)
        return self

    def effect(self, X) -> dict[int, np.ndarray]:
        X = np.asarray(X)
        out = {}
        for treated_arm, (tau0, tau1) in self.tau_hat.items():
            out[treated_arm] = self.g * tau0.predict(X) + (1 - self.g) * tau1.predict(X)
        return out


MODEL_CLASSES = {"t_learner": TLearner, "x_learner": XLearner}


def fit_model(name: str, X_train, y_train, arm_train, seed: int):
    if name not in MODEL_CLASSES:
        raise ValueError(f"unknown model: {name}")
    return MODEL_CLASSES[name](seed=seed).fit(X_train, y_train, arm_train)
