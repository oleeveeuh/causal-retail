"""DuckDB data layer builder and SQL quality gate.

Layer design (per ANALYSIS_PLAN.md §8):

- ``raw_hillstrom``            immutable verbatim lines from the checksum-pinned
                               CSV plus load provenance; never rewritten.
- ``clean_customers``          typed, parsed customer table (rebuildable, derived
                               deterministically from the raw layer).
- ``policy_split_manifest``    immutable 60/40 development/evaluation assignment,
                               stratified by arm, seed-pinned.
- ``v_experiment_analysis``    analysis view joining clean + manifest.
- ``data_quality_results``     SQL contract checks; ``run_quality_gate`` raises on
                               any FAIL so violations fail loudly.

Usage: ``python -m hillstrom.db`` (or ``make db``).
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

from .acquire import verify_file
from .config import (
    CLEAN_TABLE,
    DATASET,
    DB_PATH,
    EXPECTED_ARM_PROPORTIONS,
    QUALITY_RESULTS_TABLE,
    RAW_CSV,
    RAW_TABLE,
    RESULTS_DIR,
    SEEDS,
    SPLIT_MANIFEST_TABLE,
    SQL_DIR,
)
from .config import SPLIT_DEVELOPMENT_FRACTION as DEV_FRACTION

SQL_FILES = sorted(SQL_DIR.glob("*.sql"))


def _scalar(conn: duckdb.DuckDBPyConnection, sql: str):
    row = conn.execute(sql).fetchone()
    assert row is not None
    return row[0]


class DataQualityError(RuntimeError):
    """Raised when any SQL quality check reports FAIL."""

    def __init__(self, failures: pd.DataFrame, results: pd.DataFrame):
        self.failures = failures
        self.results = results
        names = ", ".join(failures["check_name"].tolist())
        super().__init__(f"{len(failures)} data-quality check(s) FAILED: {names}")


@dataclass
class BuildReport:
    db_path: Path
    raw_rows: int
    clean_rows: int
    manifest_rebuilt: bool
    quality: pd.DataFrame


def _run_sql(conn: duckdb.DuckDBPyConnection, sql_file: Path, params: dict[str, str]) -> None:
    template = sql_file.read_text()
    sql = template
    for key, val in params.items():
        sql = sql.replace("{{" + key + "}}", val)
    assert "{{" not in sql, f"unsubstituted parameter in {sql_file.name}"
    conn.execute(sql)


def _load_raw(conn: duckdb.DuckDBPyConnection, raw_csv: Path, sha: str, force: bool) -> int:
    """Insert verbatim lines into the immutable raw table exactly once."""
    row = conn.execute(
        f"SELECT count(*), coalesce(min(source_sha256), '') FROM {RAW_TABLE}"
    ).fetchone()
    assert row is not None
    count, existing_sha = int(row[0]), str(row[1])
    if count > 0:
        if existing_sha != sha:
            raise RuntimeError(
                f"{RAW_TABLE} holds rows from a different file ({existing_sha}); refusing to mix"
            )
        if not force:
            return count
        conn.execute(f"DELETE FROM {RAW_TABLE}")
    lines = raw_csv.read_text().splitlines()
    header, rows = lines[0], lines[1:]
    expected_header = (
        "recency,history_segment,history,mens,womens,zip_code,newbie,channel,"
        "segment,visit,conversion,spend"
    )
    if header != expected_header:
        raise RuntimeError(f"unexpected CSV header: {header!r}")
    conn.executemany(
        f"INSERT INTO {RAW_TABLE} VALUES (?, ?, ?, ?, now())",
        [(i, line, raw_csv.name, sha) for i, line in enumerate(rows, start=1)],
    )
    return len(rows)


def _manifest_ok(conn: duckdb.DuckDBPyConnection) -> bool:
    row = conn.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name = ?", [SPLIT_MANIFEST_TABLE]
    ).fetchone()
    assert row is not None
    if not int(row[0]):
        return False
    n_manifest = int(_scalar(conn, f"SELECT count(*) FROM {SPLIT_MANIFEST_TABLE}"))
    n_clean = int(_scalar(conn, f"SELECT count(*) FROM {CLEAN_TABLE}"))
    return n_manifest == n_clean and n_manifest > 0


def build_database(
    raw_csv: Path = RAW_CSV,
    db_path: Path = DB_PATH,
    force: bool = False,
    expected_rows: int | None = None,
    seed: int | None = None,
    dev_fraction: float = DEV_FRACTION,
    expected_sha256: str | None = None,
) -> BuildReport:
    """Build all layers and run the quality gate. Raises DataQualityError on FAIL.

    ``expected_sha256`` overrides the pinned production checksum (used by the
    test suite to enforce the same discipline over synthetic fixture files).
    """
    if expected_rows is None:
        expected_rows = int(DATASET["expected_row_count"])
    if seed is None:
        seed = int(SEEDS["split"])
    sha = verify_file(raw_csv, expected_sha256=expected_sha256)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(db_path))
    try:
        params = {
            "seed": str(seed),
            "expected_rows": str(expected_rows),
            "dev_fraction": str(dev_fraction),
        }
        for f in SQL_FILES:
            _run_sql(conn, f, params)
        raw_rows = _load_raw(conn, raw_csv, sha, force=force)
        # clean + views depend on raw; split manifest is immutable once valid.
        _run_sql(conn, SQL_DIR / "010_clean.sql", params)
        if force or not _manifest_ok(conn):
            conn.execute(f"DROP TABLE IF EXISTS {SPLIT_MANIFEST_TABLE}")
            _run_sql(conn, SQL_DIR / "030_split.sql", params)
            manifest_rebuilt = True
        else:
            manifest_rebuilt = False
        _run_sql(conn, SQL_DIR / "040_views.sql", params)
        _run_sql(conn, SQL_DIR / "050_quality_checks.sql", params)
        quality = run_quality_gate(conn)
        row = conn.execute(f"SELECT count(*) FROM {CLEAN_TABLE}").fetchone()
        assert row is not None
        clean_rows = int(row[0])
        return BuildReport(db_path, raw_rows, int(clean_rows), manifest_rebuilt, quality)
    finally:
        conn.close()


def run_quality_gate(conn: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Return all check rows; raise DataQualityError if any FAIL."""
    results = conn.execute(
        f"SELECT check_id, check_name, category, severity, status, detail, failure_rows "
        f"FROM {QUALITY_RESULTS_TABLE} ORDER BY check_id"
    ).df()
    failures = results[results["status"] != "PASS"]
    if len(failures):
        raise DataQualityError(failures, results)
    return results


def split_summary(conn: duckdb.DuckDBPyConnection) -> dict:
    """Development/evaluation row counts per arm from the manifest."""
    rows = conn.execute(
        f"""
        SELECT segment, split, count(*) AS n
        FROM {SPLIT_MANIFEST_TABLE} m JOIN {CLEAN_TABLE} c USING (customer_id)
        GROUP BY 1, 2 ORDER BY 1, 2
        """
    ).fetchall()
    out: dict[str, object] = {}
    by_arm: dict[str, dict[str, dict[str, int]]] = {}
    for segment, split, n in rows:
        by_arm.setdefault(str(segment), {}).setdefault(str(split), {})["n"] = int(n)
    out.update(by_arm)
    totals = conn.execute(
        f"SELECT split, count(*) FROM {SPLIT_MANIFEST_TABLE} GROUP BY 1 ORDER BY 1"
    ).fetchall()
    out["__total__"] = {str(s): {"n": int(n)} for s, n in totals}
    out["__expected_arm_proportions__"] = {
        k: round(float(v), 6) for k, v in EXPECTED_ARM_PROPORTIONS.items()
    }
    return out


def main() -> int:
    report = build_database()
    conn = duckdb.connect(str(report.db_path), read_only=True)
    try:
        summary = split_summary(conn)
    finally:
        conn.close()
    out_week1 = RESULTS_DIR / "week1"
    out_week1.mkdir(parents=True, exist_ok=True)
    report.quality.to_json(out_week1 / "quality_checks.json", orient="records", indent=2)
    report.quality.to_csv(out_week1 / "quality_checks.csv", index=False)
    (out_week1 / "split_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"db={report.db_path} raw={report.raw_rows} clean={report.clean_rows} "
          f"manifest_rebuilt={report.manifest_rebuilt}")
    print(f"quality checks: {len(report.quality)} PASS, 0 FAIL")
    print(f"split summary written to {out_week1 / 'split_summary.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
