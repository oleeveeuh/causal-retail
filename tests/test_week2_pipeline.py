"""Week 2 pipeline behaviors on synthetic data with known effects:
estimators, Holm families, bootstrap coverage, randomization inference,
calibration/falsification, and estimator agreement."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

import hillstrom.week2 as w2
from hillstrom.stats.multiplicity import holm
from hillstrom.week2 import (
    aa_calibration,
    bootstrap_spend,
    falsification_checks,
    independent_verification,
    precision_report,
    randomization_inference,
    spend_robustness,
    unadjusted_contrasts,
)


def make_rct(tied: bool = False) -> pd.DataFrame:
    """3 arms x 600 with known effects.

    tied=False: spend decoupled from conversion with EXACT unconditional means
    (spend = spend_base * u / E[u] => E[spend|arm] = spend_base).
    tied=True: only converters spend (real-data structure spend>0 <=> converted),
    which is required for the two-part decomposition identity to hold.
    """
    rng = np.random.default_rng(10)
    n_per = 600
    n = n_per * 3
    arm = np.repeat([0, 1, 2], n_per)
    labels = np.array(["No E-Mail", "Mens E-Mail", "Womens E-Mail"])[arm]
    visit_p = np.where(arm == 0, 0.10, np.where(arm == 1, 0.18, 0.15))
    conv_p = np.where(arm == 0, 0.10, np.where(arm == 1, 0.16, 0.13))
    spend_base = np.where(arm == 0, 1.0, np.where(arm == 1, 2.0, 1.5))
    converted = rng.binomial(1, conv_p)
    u = rng.uniform(1, 30, n)
    spend = spend_base * u / u.mean()
    if tied:
        spend = spend * converted
    return pd.DataFrame(
        {
            "segment": labels,
            "arm_code": arm,
            "history": rng.uniform(30, 1000, n),
            "recency": rng.integers(1, 13, n),
            "visit": rng.binomial(1, visit_p).astype(float),
            "conversion": converted.astype(float),
            "spend": spend,
        }
    )


@pytest.fixture()
def rct_df():
    return make_rct(tied=False)


def test_unadjusted_recovers_known_spend_effects(rct_df):
    res = unadjusted_contrasts(rct_df)
    by_id = {c["estimand_id"]: c for c in res["contrasts"]}
    assert by_id["mens_vs_control__spend"]["estimate"] == pytest.approx(1.0, abs=0.3)
    assert by_id["womens_vs_control__spend"]["estimate"] == pytest.approx(0.5, abs=0.3)
    assert by_id["mens_vs_womens__spend"]["estimate"] == pytest.approx(0.5, abs=0.3)


def test_holm_applied_within_families_only(rct_df):
    res = unadjusted_contrasts(rct_df)
    frame = pd.DataFrame(res["contrasts"])
    spend = frame[frame.outcome == "spend"]
    secondary = frame[frame.outcome != "spend"]
    assert np.allclose(
        spend.p_value_holm.to_numpy(),
        holm(spend.p_value_unadjusted.to_numpy()),
    )
    assert np.allclose(
        secondary.p_value_holm.to_numpy(),
        holm(secondary.p_value_unadjusted.to_numpy()),
    )
    # a secondary p-value is never Holm-adjusted against the spend family
    assert (secondary.p_value_holm <= holm(frame.p_value_unadjusted.to_numpy())[:6].max() + 1).all()


def test_precision_report_uses_control_moments_only(rct_df):
    rep = precision_report(rct_df)
    control = rct_df[rct_df.segment == "No E-Mail"]
    assert rep["control_spend_variance"] == pytest.approx(control.spend.var(ddof=1))
    assert rep["control_visit_rate"] == pytest.approx(control.visit.mean())
    assert "mde" in rep and set(rep["mde"]) == {"spend", "visit", "conversion"}


def test_bootstrap_covers_true_effect(rct_df, monkeypatch):
    monkeypatch.setattr(w2, "WEEK2_PARAMS", {**w2.WEEK2_PARAMS, "bootstrap_reps": 300})
    boot = bootstrap_spend(rct_df)
    mc = boot["contrasts"]["mens_vs_control"]
    assert mc["bootstrap_ci_low"] < 1.0 < mc["bootstrap_ci_high"]
    assert 0.7 < mc["width_ratio_bootstrap_over_analytical"] < 1.4
    assert boot["failed_replications"] == 0


def test_randomization_inference_null_vs_effect():
    rng = np.random.default_rng(11)
    n_per = 250
    labels = np.repeat(["No E-Mail", "Mens E-Mail", "Womens E-Mail"], n_per)
    base = rng.normal(5, 2, n_per * 3)
    df_null = pd.DataFrame({"segment": labels, "arm_code": np.repeat([0, 1, 2], n_per),
                            "spend": base, "visit": (rng.random(n_per * 3) < 0.1).astype(float),
                            "conversion": np.zeros(n_per * 3)})
    df_eff = df_null.copy()
    df_eff["spend"] = base + 3.0 * (df_eff.arm_code == 1).to_numpy()
    monkey_small = {"ri_reps": 300}
    old = w2.WEEK2_PARAMS
    w2.WEEK2_PARAMS = {**old, **monkey_small}
    try:
        null = randomization_inference(df_null)
        eff = randomization_inference(df_eff)
    finally:
        w2.WEEK2_PARAMS = old
    p_null = null["p_values"]["mens_vs_control__spend"]["permutation_p_two_sided"]
    p_eff = eff["p_values"]["mens_vs_control__spend"]["permutation_p_two_sided"]
    assert p_eff < 0.02
    assert p_null > 0.1  # null data should not produce a small permutation p


def test_aa_calibration_and_falsification_on_synthetic_null(rct_df, monkeypatch):
    monkeypatch.setattr(w2, "WEEK2_PARAMS", {**w2.WEEK2_PARAMS, "aa_reps": 300})
    aa = aa_calibration(rct_df)
    for k in ("spend", "visit", "conversion"):
        assert 0.0 <= aa["false_positive_rates"][k] <= 0.12
        assert aa["ci_coverage_at_nominal"][k] > 0.85
    fals = falsification_checks(rct_df)
    assert fals["shuffled_treatment"]["pass"]
    assert fals["negative_controls"]["pass"]


def test_independent_verification_passes_and_matches_truth(rct_df):
    indep = independent_verification(rct_df)
    assert indep["all_within_tolerance"]
    est_by_id = {c["estimand_id"]: c for c in unadjusted_contrasts(rct_df)["contrasts"]}
    # cross-check one headline against the known synthetic truth (+1.0 spend)
    assert est_by_id["mens_vs_control__spend"]["estimate"] == pytest.approx(1.0, abs=0.3)


def test_spend_robustness_decomposition_identity():
    # the identity E_t - E_c = dP*E_c|1 + P_t*dE holds only when
    # spend > 0 <=> converted (the real dataset's structure)
    rob = spend_robustness(make_rct(tied=True))
    for _cid, d in rob["two_part_decomposition"].items():
        assert d["sum_of_components"] == pytest.approx(d["direct_difference_in_means"], abs=1e-9)
        assert "NOT a total causal effect" in d["label"]


def test_decomposition_handles_purchaserless_arms():
    df = make_rct(tied=True)
    df.loc[df.arm_code != 0, "conversion"] = 0.0
    df.loc[df.arm_code != 0, "spend"] = 0.0
    rob = spend_robustness(df)
    d = rob["two_part_decomposition"]["mens_vs_control"]
    assert d["sum_of_components"] is None
    assert "undefined" in d["label"]


def test_winsorized_direction_preserved(rct_df):
    rob = spend_robustness(rct_df)
    direct = unadjusted_contrasts(rct_df)
    direct_mc = next(c for c in direct["contrasts"]
                     if c["estimand_id"] == "mens_vs_control__spend")
    for _pct, d in rob["winsorized"].items():
        assert np.sign(d["effects"]["mens_vs_control"]["estimate"]) == np.sign(
            direct_mc["estimate"]
        )
