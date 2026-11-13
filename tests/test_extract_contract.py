"""Tableau extract contract: stable schemas, no customer-level fields,
manifest with checksums (ANALYSIS_PLAN.md §23.9)."""

from __future__ import annotations

import pandas as pd
import pytest

from hillstrom.tableau_extract import BANNED_COLUMNS, SCHEMAS, _check_contract


def test_all_extract_schemas_declared():
    assert set(SCHEMAS) >= {
        "experiment_overview.csv",
        "treatment_effects.csv",
        "outcome_hierarchy.csv",
        "segment_effects.csv",
        "policy_comparison.csv",
        "calibration.csv",
        "cost_sensitivity.csv",
    }


def test_schemas_contain_no_identifier_columns():
    for name, cols in SCHEMAS.items():
        banned = set(cols) & BANNED_COLUMNS
        assert not banned, f"{name} schema exposes banned columns: {banned}"
    # the ban list covers the raw-level fields that must never ship
    assert {"customer_id", "line_text"} <= BANNED_COLUMNS


def test_check_contract_enforces_column_order():
    SCHEMAS["order_test.csv"] = ["a", "b"]
    try:
        df = pd.DataFrame({"a": [1], "b": [2]})
        _check_contract("order_test.csv", df)
        with pytest.raises(AssertionError):
            _check_contract("order_test.csv", df[["b", "a"]])
    finally:
        del SCHEMAS["order_test.csv"]


def test_check_contract_rejects_banned_and_empty():
    df = pd.DataFrame([{"a": 1, "customer_id": 5}])
    SCHEMAS["temp.csv"] = ["a", "customer_id"]
    try:
        with pytest.raises(AssertionError):
            _check_contract("temp.csv", df)
        with pytest.raises(AssertionError):
            _check_contract("temp.csv", pd.DataFrame(columns=["a", "customer_id"]))
    finally:
        del SCHEMAS["temp.csv"]


def test_published_extract_contract_when_artifacts_exist():
    """If Week 3 artifacts exist, verify the published manifest matches disk."""
    import json

    from hillstrom.config import RESULTS_DIR

    manifest_path = RESULTS_DIR / "week3" / "extracts" / "manifest.json"
    if not manifest_path.exists():
        pytest.skip("extracts not built yet (run `make extracts`)")
    manifest = json.loads(manifest_path.read_text())
    assert manifest["no_customer_level_fields"] is True
    for entry in manifest["files"]:
        path = manifest_path.parent / entry["file"]
        assert path.exists()
        frame = pd.read_csv(path)
        assert len(frame) == entry["rows"]
        assert list(frame.columns) == entry["columns"]
        import hashlib

        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
