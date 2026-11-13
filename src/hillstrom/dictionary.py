"""Data dictionary and covariate encoding.

Classifies every field per ANALYSIS_PLAN.md §8 and provides the single
pre-treatment design-matrix builder used by balance diagnostics (Week 1),
covariate adjustment (Week 2), and policy models (Week 3). Keeping one
encoder guarantees the same feature semantics everywhere.
"""

from __future__ import annotations

import pandas as pd

from .config import (
    BINARY_COVARIATES,
    CATEGORICAL_COVARIATES,
    DERIVED_OTHER,
    DERIVED_PRE_TREATMENT,
    IDENTIFIERS,
    NUMERIC_COVARIATES,
    POST_TREATMENT_OUTCOMES,
    PRE_TREATMENT_COVARIATES,
    TREATMENT,
)

#: field -> role, mirrors data/README.md.
FIELD_ROLES: dict[str, str] = {
    "customer_id": "identifier",
    "recency": "pre_treatment_covariate",
    "history_segment": "pre_treatment_covariate_derived",
    "history_segment_code": "pre_treatment_covariate_derived",
    "history": "pre_treatment_covariate",
    "mens": "pre_treatment_covariate",
    "womens": "pre_treatment_covariate",
    "zip_code": "pre_treatment_covariate",
    "newbie": "pre_treatment_covariate",
    "channel": "pre_treatment_covariate",
    "segment": "treatment",
    "arm_code": "treatment_derived",
    "visit": "post_treatment_outcome",
    "conversion": "post_treatment_outcome",
    "spend": "post_treatment_outcome",
    "split": "derived_split",
}


def validate_field_roles() -> None:
    """Contract checks on the dictionary itself; raises on violation."""
    for f in POST_TREATMENT_OUTCOMES:
        assert FIELD_ROLES[f] == "post_treatment_outcome", f
        assert f not in PRE_TREATMENT_COVARIATES, f
        assert f not in POLICY_FEATURES(), f
    assert FIELD_ROLES[TREATMENT] == "treatment"
    covered = set(PRE_TREATMENT_COVARIATES) | {TREATMENT} | set(POST_TREATMENT_OUTCOMES)
    covered |= set(IDENTIFIERS) | set(DERIVED_PRE_TREATMENT) | set(DERIVED_OTHER)
    assert covered == set(FIELD_ROLES), f"unclassified fields: {set(FIELD_ROLES) - covered}"


def policy_feature_columns() -> list[str]:
    """Expanded policy feature columns (numeric + encoded categoricals)."""
    cols = list(NUMERIC_COVARIATES) + list(BINARY_COVARIATES)
    for dummies in CATEGORICAL_COVARIATES.values():
        cols.extend(dummies)
    return cols


def POLICY_FEATURES() -> list[str]:  # noqa: N802 - mirrors config constant
    return policy_feature_columns()


#: dummy column -> raw level it indicates (reference levels absent by design)
DUMMY_LEVELS = {
    "channel_web": "Web",
    "channel_multichannel": "Multichannel",
    "zip_urban": "Urban",
    "zip_rural": "Rural",
}


def encode_covariates(df: pd.DataFrame) -> pd.DataFrame:
    """Pre-treatment design matrix with deterministic dummy encoding.

    Numeric: recency, history. Binary: mens, womens, newbie.
    Categorical (drop-first, reference level documented in config):
    channel -> channel_web, channel_multichannel (ref Phone);
    zip_code -> zip_urban, zip_rural (ref 'Surburban').
    Column order is fixed. Contains no treatment or outcome columns.
    """
    out = pd.DataFrame(index=df.index)
    for c in NUMERIC_COVARIATES + BINARY_COVARIATES:
        out[c] = pd.to_numeric(df[c]).astype(float)
    for src, dummies in CATEGORICAL_COVARIATES.items():
        for name in dummies:
            out[name] = (df[src].astype(str) == DUMMY_LEVELS[name]).astype(float)
    expected = policy_feature_columns()
    assert list(out.columns) == expected, (list(out.columns), expected)
    return out


def validate_contract(df: pd.DataFrame) -> None:
    """Validate a clean customer table against the dataset contract."""
    required = set(FIELD_ROLES) - {"split"}
    missing = required - set(df.columns)
    assert not missing, f"missing columns: {sorted(missing)}"
    for f in POST_TREATMENT_OUTCOMES:
        col = df[f]
        if f == "spend":
            assert (col >= 0).all(), f"{f} must be nonnegative"
        else:
            assert col.isin([0, 1]).all(), f"{f} must be binary"
    validate_field_roles()
