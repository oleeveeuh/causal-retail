"""Frozen 60/40 policy split: overlap, coverage, stratification,
reproducibility, seed dependence, and outcome independence."""

from __future__ import annotations

import duckdb

from conftest import build_test_db, make_synthetic_rows, write_csv

MANIFEST = "policy_split_manifest"


def manifest_rows(conn):
    return conn.execute(
        f"SELECT customer_id, arm_code, split FROM {MANIFEST} ORDER BY customer_id"
    ).fetchall()


def test_split_no_overlap_and_complete_coverage(db):
    rows = manifest_rows(db)
    ids = [r[0] for r in rows]
    n_clean = db.execute("SELECT count(*) FROM clean_customers").fetchone()[0]
    assert len(ids) == len(set(ids)) == n_clean  # unique and covers everyone
    splits = {r[0]: r[2] for r in rows}
    assert set(splits.values()) == {"development", "evaluation"}


def test_split_stratified_by_arm(db):
    rows = db.execute(
        f"""
        SELECT arm_code,
               sum(CASE WHEN split='development' THEN 1 ELSE 0 END) AS n_dev,
               count(*) AS n_arm
        FROM {MANIFEST} GROUP BY arm_code ORDER BY arm_code
        """
    ).fetchall()
    assert len(rows) == 3
    for _arm_code, n_dev, n_arm in rows:
        assert n_dev == int(0.6 * n_arm // 1)  # floor(0.6 * n_arm), exactly
        assert n_arm == 30  # balanced fixture


def test_split_reproducible(tmp_path, synthetic_raw_csv):
    paths = []
    for i in range(2):
        p = tmp_path / f"replica_{i}.duckdb"
        build_test_db(synthetic_raw_csv, p)
        paths.append(p)
    conns = [duckdb.connect(str(p), read_only=True) for p in paths]
    try:
        assert manifest_rows(conns[0]) == manifest_rows(conns[1])
    finally:
        for c in conns:
            c.close()


def test_split_depends_on_seed(tmp_path, synthetic_raw_csv):
    p1 = tmp_path / "seed_a.duckdb"
    p2 = tmp_path / "seed_b.duckdb"
    build_test_db(synthetic_raw_csv, p1, seed=111)
    build_test_db(synthetic_raw_csv, p2, seed=222)
    c1, c2 = duckdb.connect(str(p1), read_only=True), duckdb.connect(str(p2), read_only=True)
    try:
        a, b = manifest_rows(c1), manifest_rows(c2)
        assert a != b
        assert [r[0] for r in a] == [r[0] for r in b]  # same customers, new assignment
    finally:
        c1.close()
        c2.close()


def test_split_independent_of_outcomes(tmp_path, synthetic_raw_csv):
    """Rewriting the post-treatment columns must not move a single customer."""
    import numpy as np

    rows_a = make_synthetic_rows()
    rows_b = [dict(r) for r in rows_a]
    rng = np.random.default_rng(99)
    visits = [int(v) for v in rng.integers(0, 2, len(rows_b))]
    for i, row in enumerate(rows_b):
        row["visit"] = visits[i]
        row["conversion"] = 0
        row["spend"] = "0.00"
    csv_a, csv_b = tmp_path / "a.csv", tmp_path / "b.csv"
    write_csv(csv_a, rows_a)
    write_csv(csv_b, rows_b)
    p1, p2 = tmp_path / "a.duckdb", tmp_path / "b.duckdb"
    build_test_db(csv_a, p1)
    build_test_db(csv_b, p2)
    c1, c2 = duckdb.connect(str(p1), read_only=True), duckdb.connect(str(p2), read_only=True)
    try:
        assert manifest_rows(c1) == manifest_rows(c2)
    finally:
        c1.close()
        c2.close()


def test_experiment_view_joins_clean_and_manifest(db):
    n_view = db.execute("SELECT count(*) FROM v_experiment_analysis").fetchone()[0]
    n_clean = db.execute("SELECT count(*) FROM clean_customers").fetchone()[0]
    assert n_view == n_clean == 90
    cols = {r[0] for r in db.execute("DESCRIBE v_experiment_analysis").fetchall()}
    assert {"customer_id", "segment", "arm_code", "visit", "conversion", "spend", "split"} <= cols


def test_split_summary_recorded(tmp_path, synthetic_raw_csv):
    from hillstrom.db import split_summary

    p = tmp_path / "s.duckdb"
    build_test_db(synthetic_raw_csv, p)
    conn = duckdb.connect(str(p), read_only=True)
    try:
        summary = split_summary(conn)
    finally:
        conn.close()
    assert summary["__total__"]["development"]["n"] == 54  # 3 arms x 30 x 0.6
    assert summary["__total__"]["evaluation"]["n"] == 36
    for arm in ("Mens E-Mail", "Womens E-Mail", "No E-Mail"):
        assert summary[arm]["development"]["n"] == 18
        assert summary[arm]["evaluation"]["n"] == 12


def test_manifest_rebuild_with_force_is_identical(tmp_path, synthetic_raw_csv):
    p = tmp_path / "f.duckdb"
    build_test_db(synthetic_raw_csv, p)
    report = build_test_db(synthetic_raw_csv, p, force=True)
    assert report.manifest_rebuilt
    conn = duckdb.connect(str(p), read_only=True)
    try:
        assert conn.execute(f"SELECT count(*) FROM {MANIFEST}").fetchone()[0] == 90
    finally:
        conn.close()
