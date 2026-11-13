"""Field-role contract: post-treatment outcomes can never enter policy features."""

from __future__ import annotations

import pandas as pd
import pytest

from hillstrom.config import POST_TREATMENT_OUTCOMES, PRE_TREATMENT_COVARIATES, TREATMENT
from hillstrom.dictionary import (
    FIELD_ROLES,
    encode_covariates,
    policy_feature_columns,
    validate_contract,
    validate_field_roles,
)


def test_outcomes_classified_post_treatment():
    for f in ("visit", "conversion", "spend"):
        assert FIELD_ROLES[f] == "post_treatment_outcome"
        assert f in POST_TREATMENT_OUTCOMES


def test_outcomes_absent_from_policy_features():
    feats = policy_feature_columns()
    for f in POST_TREATMENT_OUTCOMES:
        assert f not in feats, f"{f} must not be a policy feature"
    for f in PRE_TREATMENT_COVARIATES:
        assert f in feats or f in ("channel", "zip_code")  # encoded dummies cover these


def test_dictionary_internal_consistency():
    validate_field_roles()  # raises on violation


def test_encode_covariates_columns_and_reference_levels():
    df = pd.DataFrame(
        {
            "recency": [1, 2],
            "history": [100.0, 300.0],
            "mens": [1, 0],
            "womens": [1, 1],
            "newbie": [0, 1],
            "channel": ["Phone", "Multichannel"],
            "zip_code": ["Surburban", "Urban"],
            "segment": ["Mens E-Mail", "No E-Mail"],
            "visit": [0, 1],
            "conversion": [0, 0],
            "spend": [0.0, 50.0],
        }
    )
    enc = encode_covariates(df)
    assert list(enc.columns) == policy_feature_columns()
    # reference levels encoded implicitly: no dummy columns for Phone/Surburban
    assert "channel_multichannel" in enc.columns and enc["channel_multichannel"].iloc[1] == 1.0
    assert enc["zip_urban"].iloc[1] == 1.0
    # no treatment or outcome leakage into the design matrix
    for forbidden in POST_TREATMENT_OUTCOMES + [TREATMENT, "arm_code", "segment"]:
        assert forbidden not in enc.columns


def test_validate_contract_rejects_bad_outcomes():
    df = pd.DataFrame(
        {
            "customer_id": [1, 2],
            "recency": [1, 2],
            "history_segment": ["1) $0 - $100", "2) $100 - $200"],
            "history_segment_code": [1, 2],
            "history": [50.0, 150.0],
            "mens": [1, 0],
            "womens": [0, 1],
            "zip_code": ["Urban", "Rural"],
            "newbie": [0, 1],
            "channel": ["Web", "Phone"],
            "segment": ["Mens E-Mail", "No E-Mail"],
            "arm_code": [1, 0],
            "visit": [1, 0],
            "conversion": [0, 0],
            "spend": [0.0, 20.0],
        }
    )
    validate_contract(df)
    df_bad = df.copy()
    df_bad.loc[0, "spend"] = -5.0
    with pytest.raises(AssertionError):
        validate_contract(df_bad)
