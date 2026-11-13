"""Acquisition: checksum verification and mirror fallback fail loudly."""

from __future__ import annotations

import hashlib

import pytest

import hillstrom.acquire as acquire_mod
from hillstrom.acquire import ChecksumError, acquire, sha256_of, verify_file


@pytest.fixture(autouse=True)
def redirect_provenance(tmp_path, monkeypatch):
    """Never let acquisition tests write provenance into the real repo."""
    monkeypatch.setattr(acquire_mod, "RESULTS_DIR", tmp_path / "results")


@pytest.fixture()
def contract_for(tmp_path, monkeypatch):
    """Point the dataset contract at a small fixture file."""
    body = b"col1,col2\n1,2\n"
    path = tmp_path / "fixture.csv"
    path.write_bytes(body)
    sha = hashlib.sha256(body).hexdigest()
    monkeypatch.setattr(acquire_mod, "DATASET", dict(acquire_mod.DATASET))
    acquire_mod.DATASET["expected_sha256"] = sha
    acquire_mod.DATASET["expected_size_bytes"] = len(body)
    return path, sha


def test_verify_file_accepts_matching_file(contract_for):
    path, _ = contract_for
    assert verify_file(path) == acquire_mod.DATASET["expected_sha256"]


def test_verify_file_rejects_corrupt_content(contract_for, tmp_path):
    path, _ = contract_for
    bad = tmp_path / "bad.csv"
    bad.write_bytes(b"tampered")
    with pytest.raises(ChecksumError):
        verify_file(bad)


def test_verify_file_rejects_wrong_size(contract_for, tmp_path, monkeypatch):
    path, _ = contract_for
    bad = tmp_path / "wrong_size.csv"
    bad.write_bytes(b"col1,col2\n1,2\nextra\n")
    with pytest.raises(ChecksumError):
        verify_file(bad)


def test_acquire_downloads_from_first_working_mirror(contract_for, tmp_path):
    path, _ = contract_for
    good = tmp_path / "mirror_good.csv"
    good.write_bytes(path.read_bytes())
    bad = tmp_path / "mirror_bad.csv"
    bad.write_bytes(b"garbage")
    out_dir = tmp_path / "raw_out"
    record = acquire(
        raw_csv=out_dir / path.name,
        mirrors=[bad.as_uri(), good.as_uri()],
    )
    assert (out_dir / path.name).read_bytes() == path.read_bytes()
    assert record["verified_sha256"] == acquire_mod.DATASET["expected_sha256"]
    assert record["resolved_source_url"] == good.as_uri()
    assert record["retrieval_mode"] == "downloaded"


def test_acquire_reuses_verified_local_file_without_download(contract_for, tmp_path, monkeypatch):
    path, _ = contract_for
    target = tmp_path / "raw" / path.name
    target.parent.mkdir()
    target.write_bytes(path.read_bytes())
    called = []
    monkeypatch.setattr(acquire_mod, "_download", lambda url, dest: called.append(url))
    record = acquire(raw_csv=target, mirrors=["file:///nonexistent"])
    assert called == []
    assert record["retrieval_mode"].startswith("reused")


def test_acquire_redownloads_corrupt_local_file(contract_for, tmp_path):
    path, _ = contract_for
    target = tmp_path / "raw" / path.name
    target.parent.mkdir()
    target.write_bytes(b"corrupted bytes")
    good = tmp_path / "mirror.csv"
    good.write_bytes(path.read_bytes())
    record = acquire(raw_csv=target, mirrors=[good.as_uri()])
    assert target.read_bytes() == path.read_bytes()
    assert record["retrieval_mode"] == "downloaded"


def test_acquire_raises_when_all_mirrors_fail(contract_for, tmp_path):
    with pytest.raises(ChecksumError, match="manual download"):
        acquire(raw_csv=tmp_path / "out.csv", mirrors=["file:///nonexistent"])


def test_sha256_known_value():
    assert sha256_of(__file__) == hashlib.sha256(open(__file__, "rb").read()).hexdigest()
