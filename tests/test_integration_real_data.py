"""Integration with the real 64,000-row Hillstrom file.

Runs only when data/raw/hillstrom.csv exists (after `make acquire`);
builds the production database in a temp directory and validates the
full contract: gate pass, arm balance, split properties, manifest reuse.
"""

from __future__ import annotations

import duckdb
import pytest

from hillstrom.config import DATASET, RAW_CSV, SEEDS
from hillstrom.db import build_database

pytestmark = pytest.mark.skipif(
    not RAW_CSV.exists(), reason="raw data not acquired yet (run `make acquire`)"
)


@pytest.fixture(scope="module")
def real_db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("real") / "hillstrom.duckdb"
    build_database(raw_csv=RAW_CSV, db_path=path, expected_rows=DATASET["expected_row_count"],
                   seed=SEEDS["split"])
    return path


def test_row_count_matches_contract(real_db_path):
    conn = duckdb.connect(str(real_db_path), read_only=True)
    try:
        n = conn.execute("SELECT count(*) FROM clean_customers").fetchone()[0]
    finally:
        conn.close()
    assert n == DATASET["expected_row_count"]


def test_arms_near_equal_thirds(real_db_path):
    conn = duckdb.connect(str(real_db_path), read_only=True)
    try:
        counts = dict(
            conn.execute("SELECT segment, count(*) FROM clean_customers GROUP BY 1").fetchall()
        )
    finally:
        conn.close()
    total = sum(counts.values())
    assert set(counts) == {"No E-Mail", "Mens E-Mail", "Womens E-Mail"}
    for _label, n in counts.items():
        assert abs(n - total / 3) <= 0.01 * total


def test_split_properties_on_real_data(real_db_path):
    conn = duckdb.connect(str(real_db_path), read_only=True)
    try:
        rows = conn.execute(
            """
            SELECT arm_code,
                   sum(CASE WHEN split='development' THEN 1 ELSE 0 END),
                   count(*)
            FROM policy_split_manifest GROUP BY arm_code ORDER BY arm_code
            """
        ).fetchall()
        view_n = conn.execute("SELECT count(*) FROM v_experiment_analysis").fetchone()[0]
    finally:
        conn.close()
    assert view_n == DATASET["expected_row_count"]
    assert len(rows) == 3
    for _arm_code, n_dev, n_arm in rows:
        assert n_dev == int(0.6 * n_arm // 1)


def test_manifest_reused_on_rebuild(real_db_path, tmp_path_factory):
    """A second build without force reuses the valid immutable manifest."""
    report = build_database(
        raw_csv=RAW_CSV,
        db_path=real_db_path,
        expected_rows=DATASET["expected_row_count"],
        seed=SEEDS["split"],
    )
    assert report.manifest_rebuilt is False
    assert len(report.quality) >= 20
    assert (report.quality["status"] == "PASS").all()


def test_real_gate_fails_on_corrupt_copy(tmp_path_factory, monkeypatch):
    """A tampered raw file must be rejected at load time (checksum gate)."""
    src = tmp_path_factory.mktemp("corrupt") / "hillstrom.csv"
    body = RAW_CSV.read_text().splitlines()
    body[1] = body[1].rsplit(",", 1)[0] + ",-5.00"  # corrupt the first data row's spend
    src.write_text("\n".join(body) + "\n")
    from hillstrom.acquire import ChecksumError

    with pytest.raises(ChecksumError):
        build_database(raw_csv=src, db_path=tmp_path_factory.mktemp("cbin") / "c.duckdb",
                       expected_rows=DATASET["expected_row_count"], seed=SEEDS["split"])
