"""Deterministic, checksum-verified data acquisition with manual fallback.

`python -m hillstrom.acquire` downloads the pinned Hillstrom CSV from the
first reachable mirror, verifies SHA-256 and byte size against the contract
in config.DATASET, writes it atomically to data/raw/hillstrom.csv, and emits
a provenance record to results/week1/provenance.json. Idempotent: an already
verified local file is reused without re-downloading.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import urllib.request
from datetime import date
from pathlib import Path

from .config import DATASET, MIRRORS, RAW_CSV, RESULTS_DIR


class ChecksumError(RuntimeError):
    """Raised when a downloaded or local file violates the pinned contract."""


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path: Path, expected_sha256: str | None = None) -> str:
    """Verify SHA-256 (and byte size under the production contract); return checksum.

    ``expected_sha256`` overrides the pinned production checksum, which lets
    tests and synthetic fixtures enforce the same checksum discipline against
    their own files.
    """
    if not path.exists():
        raise ChecksumError(f"missing file: {path}")
    actual = sha256_of(path)
    production_contract = expected_sha256 is None
    expected = expected_sha256 or DATASET["expected_sha256"]
    if actual != expected:
        raise ChecksumError(
            f"SHA-256 mismatch for {path.name}: expected {expected}, got {actual}"
        )
    if production_contract and path.stat().st_size != DATASET["expected_size_bytes"]:
        raise ChecksumError(
            f"size mismatch for {path.name}: expected {DATASET['expected_size_bytes']}, "
            f"got {path.stat().st_size}"
        )
    return actual


def _download(url: str, dest: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as resp, tempfile.NamedTemporaryFile(
        dir=dest.parent, delete=False
    ) as tmp:
        shutil.copyfileobj(resp, tmp)
        tmp_path = Path(tmp.name)
    tmp_path.replace(dest)


def write_provenance(path: Path, source_url: str | None, mode: str,
                     out_dir: Path | None = None) -> dict:
    """Persist the acquisition record; callers may redirect out_dir (tests)."""
    record = {
        **DATASET,
        "file_name": path.name,
        "retrieval_mode": mode,
        "resolved_source_url": source_url or "(manual download)",
        "verified_sha256": DATASET["expected_sha256"],
        "verified_size_bytes": DATASET["expected_size_bytes"],
        "verified_row_count": DATASET["expected_row_count"],
        "verification_date": date.today().isoformat(),
    }
    out = (out_dir or RESULTS_DIR) / "week1" / "provenance.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=2) + "\n")
    return record


def acquire(raw_csv: Path = RAW_CSV, mirrors: list[str] | None = None) -> dict:
    """Acquire and verify the raw file; return the provenance record."""
    mirrors = mirrors if mirrors is not None else MIRRORS
    if raw_csv.exists():
        try:
            verify_file(raw_csv)
            return write_provenance(raw_csv, None, mode="reused verified local file")
        except ChecksumError:
            # Corrupt or stale local copy: re-download rather than trust it.
            raw_csv.unlink()
    last_err: Exception | None = None
    for url in mirrors:
        try:
            raw_csv.parent.mkdir(parents=True, exist_ok=True)
            _download(url, raw_csv)
            verify_file(raw_csv)
            return write_provenance(raw_csv, url, mode="downloaded")
        except Exception as err:  # try next mirror
            last_err = err
            if raw_csv.exists():
                raw_csv.unlink()
    raise ChecksumError(
        "All mirrors failed; perform the manual download documented in data/README.md. "
        f"Last error: {last_err}"
    )


if __name__ == "__main__":
    record = acquire()
    print(f"verified {record['file_name']} sha256={record['verified_sha256']}")
