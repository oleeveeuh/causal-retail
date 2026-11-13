"""Fully interacted regression adjustment (Lin estimator) with robust SEs.

ATE regression: Y ~ 1 + T + (X - xbar) + T*(X - xbar), where covariates are
centered on the pooled sample. With full treatment-by-covariate interactions
and centering, the treatment coefficients are exactly the ATEs, and robust
(HC1) standard errors apply (Lin 2013). Reference arm = control.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from ..dictionary import encode_covariates


def center_covariates(covariates: pd.DataFrame) -> pd.DataFrame:
    """Center each covariate on the pooled sample mean (deterministic)."""
    return covariates - covariates.mean(axis=0)


def fit_ate_regression(
    y: np.ndarray,
    arm_code: np.ndarray,
    covariates_raw: pd.DataFrame,
    robust: str = "HC1",
):
    """Fit the fully interacted ANCOVA and return per-arm ATE inference.

    arm_code: 0 = control (reference), 1 = Mens E-Mail, 2 = Womens E-Mail.
    Returns a statsmodels results object; treatment coefficients t_mens /
    t_womens are ATE_M / ATE_W, and the Mens-Womens contrast is available via
    `contrast_mens_vs_womens`.
    """
    y = np.asarray(y, dtype=float)
    arm = np.asarray(arm_code)
    if not np.isin(arm, [0, 1, 2]).all():
        raise ValueError("arm_code must contain only 0, 1, 2")
    X = center_covariates(encode_covariates(covariates_raw))
    design = pd.DataFrame(index=X.index)
    design["t_mens"] = (arm == 1).astype(float)
    design["t_womens"] = (arm == 2).astype(float)
    for col in X.columns:
        design[col] = X[col].to_numpy()
        design[f"t_mens_x_{col}"] = design["t_mens"] * design[col]
        design[f"t_womens_x_{col}"] = design["t_womens"] * design[col]
    design = sm.add_constant(design, has_constant="add")
    model = sm.OLS(y, design)
    return model.fit(cov_type=robust)


def extract_arm_effects(results) -> dict:
    """Treatment coefficients (ATEs) with robust SEs, CIs, p-values."""
    out = {}
    for name, label in (("t_mens", "mens_vs_control"), ("t_womens", "womens_vs_control")):
        out[label] = {
            "estimate": float(results.params[name]),
            "se": float(results.bse[name]),
            "ci_low": float(results.conf_int().loc[name, 0]),
            "ci_high": float(results.conf_int().loc[name, 1]),
            "p_value": float(results.pvalues[name]),
        }
    return out


def contrast_mens_vs_womens(results) -> dict:
    """Mens - Womens contrast via linear combination of treatment coefficients."""
    names = list(results.params.index)
    w = pd.Series(0.0, index=names)
    w["t_mens"] = 1.0
    w["t_womens"] = -1.0
    test = results.t_test(w.values)
    est = float(np.ravel(np.asarray(test.effect))[0])
    se = float(np.ravel(np.asarray(test.sd))[0])
    ci = np.ravel(np.asarray(test.conf_int(alpha=0.05)))
    return {
        "estimate": est,
        "se": se,
        "ci_low": float(ci[0]),
        "ci_high": float(ci[1]),
        "p_value": float(np.ravel(np.asarray(test.pvalue))[0]),
    }
