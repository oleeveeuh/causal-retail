"""Standardized mean differences for pre-treatment covariate balance."""

from __future__ import annotations

import numpy as np
import pandas as pd


def standardized_mean_difference(x_treatment: np.ndarray, x_control: np.ndarray) -> float:
    """SMD = (mean_t - mean_c) / pooled SD, pooled over the two arms.

    Pooled SD = sqrt((s_t^2 + s_c^2) / 2) with sample SDs (ddof=1). Applies to
    continuous and 0/1 indicators alike. Returns 0.0 when both arms are constant.
    """
    x_treatment = np.asarray(x_treatment, dtype=float)
    x_control = np.asarray(x_control, dtype=float)
    s_t = x_treatment.std(ddof=1)
    s_c = x_control.std(ddof=1)
    pooled = np.sqrt((s_t**2 + s_c**2) / 2)
    if pooled == 0:
        return 0.0
    return float((x_treatment.mean() - x_control.mean()) / pooled)


def smd_table(
    df: pd.DataFrame,
    covariates: list[str],
    treatment_col: str,
    control_level,
) -> pd.DataFrame:
    """SMD of each covariate for every arm versus the control arm.

    Returns a tidy table: one row per (covariate, arm) with n and smd.
    Sign convention: positive = arm mean above control mean.
    """
    control_mask = df[treatment_col] == control_level
    rows = []
    for cov in covariates:
        x_c = df.loc[control_mask, cov].to_numpy(dtype=float)
        for level in df[treatment_col].unique():
            if level == control_level:
                continue
            mask = df[treatment_col] == level
            x_t = df.loc[mask, cov].to_numpy(dtype=float)
            rows.append(
                {
                    "covariate": cov,
                    "arm": level,
                    "n_treatment": int(mask.sum()),
                    "n_control": int(control_mask.sum()),
                    "smd": standardized_mean_difference(x_t, x_c),
                }
            )
    return pd.DataFrame(rows)
