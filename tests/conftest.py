"""Shared fixtures: synthetic Hillstrom-schema CSVs and built DuckDB fixtures.

The synthetic generator satisfies every cross-field contract in
sql/050_quality_checks.sql, so a fixture DB passes the gate by construction;
corruption helpers in test_quality_gate_loud.py break it deliberately.
"""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import duckdb
import numpy as np
import pytest

from hillstrom.acquire import sha256_of
from hillstrom.config import SEEDS
from hillstrom.db import build_database


def build_test_db(raw_csv, db_path, expected_rows: int | None = None,
                  seed: int = SEEDS["split"], force: bool = False):
    """build_database with the fixture file's own checksum enforced."""
    return build_database(
        raw_csv=raw_csv,
        db_path=db_path,
        expected_rows=N_ROWS if expected_rows is None else expected_rows,
        seed=seed,
        expected_sha256=sha256_of(raw_csv),
        force=force,
    )

HEADER = (
    "recency,history_segment,history,mens,womens,zip_code,newbie,channel,"
    "segment,visit,conversion,spend"
)

ARMS = ["Mens E-Mail", "Womens E-Mail", "No E-Mail"]
ZIPS = ["Surburban", "Urban", "Rural"]
CHANNELS = ["Phone", "Web", "Multichannel"]

# (label, lower, upper) for history bins 1..7 (label commas exercise normalization)
BINS = [
    ("1) $0 - $100", 30.0, 100.0),
    ("2) $100 - $200", 100.0, 200.0),
    ("3) $200 - $350", 200.0, 350.0),
    ("4) $350 - $500", 350.0, 500.0),
    ("5) $500 - $750", 500.0, 750.0),
    ("6) $750 - $1,000", 750.0, 1000.0),
    ("7) $1,000 +", 1000.0, 1200.0),
]

N_ROWS = 90


def make_synthetic_rows(n_rows: int = N_ROWS, seed: int = 7) -> list[dict]:
    """Deterministic synthetic customers honoring every dataset contract."""
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n_rows):
        bin_idx = int(rng.integers(0, len(BINS)))
        label, lo, hi = BINS[bin_idx]
        history = round(float(rng.uniform(lo, hi)), 2)
        mens = int(rng.random() < 0.55)
        womens = int(mens == 0 or rng.random() < 0.45)  # never both zero
        arm = ARMS[i % 3]
        visit = int(rng.random() < 0.15)
        conversion = int(visit == 1 and rng.random() < 0.1)
        spend = round(float(rng.uniform(20, 200)), 2) if conversion else 0.0
        rows.append(
            {
                "recency": int(rng.integers(1, 13)),
                "history_segment": label,
                "history": f"{history:.2f}",
                "mens": mens,
                "womens": womens,
                "zip_code": ZIPS[int(rng.integers(0, 3))],
                "newbie": int(rng.random() < 0.5),
                "channel": CHANNELS[int(rng.integers(0, 3))],
                "segment": arm,
                "visit": visit,
                "conversion": conversion,
                "spend": f"{spend:.2f}",
            }
        )
    # keep arms exactly balanced so the 1% balance check passes
    for i, row in enumerate(rows):
        row["segment"] = ARMS[i % 3]
    return rows


def write_csv(path, rows: list[dict]) -> None:
    """Write fixture CSV quoting comma-containing fields like the source file."""
    lines = [HEADER]
    for r in rows:
        fields = []
        for c in HEADER.split(","):
            val = str(r[c])
            fields.append(f'"{val}"' if "," in val else val)
        lines.append(",".join(fields))
    path.write_text("\n".join(lines) + "\n")


@pytest.fixture()
def synthetic_raw_csv(tmp_path) -> object:
    path = tmp_path / "raw.csv"
    write_csv(path, make_synthetic_rows())
    return path


@pytest.fixture()
def db_path(tmp_path, synthetic_raw_csv) -> Path:
    """Path to a fully built, quality-gated database over the synthetic data."""
    path = tmp_path / "hillstrom_test.duckdb"
    build_test_db(synthetic_raw_csv, path)
    return path


@pytest.fixture()
def db(db_path) -> duckdb.DuckDBPyConnection:
    conn = duckdb.connect(str(db_path))
    yield conn
    conn.close()
