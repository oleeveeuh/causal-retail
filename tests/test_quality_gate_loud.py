"""Contract violations must fail loudly: build raises DataQualityError and the
failing check is identifiable."""

from __future__ import annotations

import pytest

from conftest import build_test_db, make_synthetic_rows, write_csv
from hillstrom.db import DataQualityError


def _corrupted(tmp_path, mutate, name):
    rows = make_synthetic_rows()
    mutate(rows)
    csv = tmp_path / f"{name}.csv"
    write_csv(csv, rows)
    db_path = tmp_path / f"{name}.duckdb"
    return csv, db_path


CASES = {
    "negative_spend": (
        lambda rows: rows[3].__setitem__("spend", "-10.00"),
        "010",
    ),
    "bad_treatment_label": (
        lambda rows: rows[5].__setitem__("segment", " SMS Blast"),
        "006",
    ),
    "nonbinary_visit": (
        lambda rows: rows[7].__setitem__("visit", "2"),
        "008",
    ),
    "conversion_without_visit": (
        lambda rows: (
            rows[10].__setitem__("visit", "0"),
            rows[10].__setitem__("conversion", "1"),
            rows[10].__setitem__("spend", "80.00"),
        ),
        "018",
    ),
    "missing_row_vs_contract": (
        lambda rows: rows.pop(4),
        "001",
    ),
    "bad_recency": (
        lambda rows: rows[11].__setitem__("recency", "15"),
        "011",
    ),
    "both_flags_zero": (
        lambda rows: (
            rows[12].__setitem__("mens", "0"),
            rows[12].__setitem__("womens", "0"),
        ),
        "014",
    ),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_gate_fails_loudly(tmp_path, name):
    mutate, expected_check_id = CASES[name]
    csv, db_path = _corrupted(tmp_path, mutate, name)
    with pytest.raises(DataQualityError) as err:
        build_test_db(csv, db_path)
    failing_ids = set(err.value.failures["check_id"])
    assert expected_check_id in failing_ids, f"{name}: got {failing_ids}"


def test_passing_build_has_no_fail_rows(tmp_path, synthetic_raw_csv):
    """The clean fixture passes all checks; results table carries no FAIL rows."""
    db_path = tmp_path / "ok.duckdb"
    build_test_db(synthetic_raw_csv, db_path)
    import duckdb

    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        results = conn.execute(
            "SELECT check_id, status FROM data_quality_results ORDER BY check_id"
        ).fetchall()
    finally:
        conn.close()
    assert len(results) >= 20
    assert all(status == "PASS" for _, status in results)
