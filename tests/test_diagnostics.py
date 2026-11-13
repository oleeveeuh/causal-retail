"""Randomization diagnostics on synthetic data with known behavior."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from hillstrom.diagnostics import (
    omnibus_balance,
    propensity_falsification,
    sample_ratio_mismatch,
)


def test_srm_passes_for_balanced_arms():
    res = sample_ratio_mismatch(
        {"No E-Mail": 100, "Mens E-Mail": 100, "Womens E-Mail": 100},
        {a: 1 / 3 for a in ("No E-Mail", "Mens E-Mail", "Womens E-Mail")},
    )
    assert res["pass"] is True
    assert res["p_value"] == pytest.approx(1.0, abs=1e-9)


def test_srm_fails_for_skewed_arms():
    res = sample_ratio_mismatch(
        {"No E-Mail": 600, "Mens E-Mail": 150, "Womens E-Mail": 150},
        {a: 1 / 3 for a in ("No E-Mail", "Mens E-Mail", "Womens E-Mail")},
    )
    assert res["chi2"] > 100
    assert res["p_value"] < 1e-10
    assert res["pass"] is False


def test_srm_handles_unequal_expected_proportions():
    res = sample_ratio_mismatch(
        {"a": 500, "b": 500}, {"a": 0.5, "b": 0.5}
    )
    assert res["pass"] is True
    assert res["df"] == 1


def _synthetic_arms(n_per_arm=200, informative=False, seed=0):
    rng = np.random.default_rng(seed)
    n = n_per_arm * 3
    y = rng.normal(size=(n, 3))
    if informative:
        # shift each class separately so all three arms are separable
        y += np.repeat([0.0, 6.0, 12.0], n_per_arm)[:, None]
    return pd.DataFrame(y, columns=["f1", "f2", "f3"]), np.repeat([0, 1, 2], n_per_arm)


def test_omnibus_balance_detects_informative_features():
    X, y = _synthetic_arms(informative=True, seed=1)
    res = omnibus_balance(X, y)
    assert res["p_value"] < 1e-10
    assert res["lrt_chi2"] > 0


def test_omnibus_balance_null_features_not_flagged():
    X, y = _synthetic_arms(informative=False, seed=2)
    res = omnibus_balance(X, y)
    assert res["p_value"] > 0.01  # noise features: no detectable prediction
    assert res["df"] == 6  # 3 features x 2 non-control classes


def test_propensity_falsification_chance_level_on_noise():
    X, y = _synthetic_arms(n_per_arm=100, informative=False, seed=3)
    res = propensity_falsification(X, y, seed=SEEDS_DIAG)
    assert res["accuracy"] < 0.5  # chance is 1/3; noise should stay well below 0.5
    assert 0.4 < res["macro_auc_ovr"] < 0.65  # ~0.5 under randomization


def test_propensity_falsification_detects_predictable_assignment():
    X, y = _synthetic_arms(n_per_arm=100, informative=True, seed=4)
    res = propensity_falsification(X, y, seed=SEEDS_DIAG)
    assert res["macro_auc_ovr"] > 0.95
    assert res["accuracy"] > 0.9


SEEDS_DIAG = 20261113


def test_run_end_to_end_writes_machine_readable_outputs(db_path, tmp_path, monkeypatch):
    """Full diagnostics on the fixture DB: artifacts written, no contrast keys."""
    import hillstrom.diagnostics as diag

    out_dir = tmp_path / "results"
    fig_dir = tmp_path / "figures"
    monkeypatch.setattr(diag, "RESULTS_DIR", out_dir)
    monkeypatch.setattr(diag, "FIGURES_DIR", fig_dir)
    diag.run(db_path=db_path, seed=SEEDS_DIAG)

    payload = json.loads((out_dir / "week1" / "randomization_diagnostics.json").read_text())
    assert payload["n_customers"] == 90
    assert payload["sample_ratio_mismatch"]["pass"] is True
    assert "smd" in payload and len(payload["smd"]) > 0
    assert "omnibus_balance" in payload and "propensity_falsification" in payload
    assert payload["interpretation"]["srm_pass"] is True
    # no treatment-contrast keys anywhere in the machine-readable output
    banned_keys = {"treatment_effect", "effect", "estimate", "contrast", "lift",
                   "ate", "ci_low", "ci_high", "outcome"}
    keys: set[str] = set()

    def collect(node) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                keys.add(str(k).lower())
                collect(v)
        elif isinstance(node, list):
            for item in node:
                collect(item)

    collect(payload)
    leaked = keys & banned_keys
    assert not leaked, f"diagnostics output leaked contrast-like keys: {leaked}"
    assert (out_dir / "week1" / "balance_smd.csv").exists()
    assert (fig_dir / "week1_balance_smd.png").exists()
