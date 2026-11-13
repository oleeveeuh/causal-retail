"""Bootstrap preserves arm structure; permutations preserve arm counts."""

from __future__ import annotations

import numpy as np
import pytest

from hillstrom.stats.resampling import (
    arm_counts,
    bootstrap_indices_by_arm,
    permutation_arm_labels,
)


@pytest.fixture()
def labels():
    return np.array(["a", "b", "a", "c", "b", "a", "c", "a"])  # a:4 b:2 c:2


def test_bootstrap_draws_within_arm_only(labels):
    idx = next(bootstrap_indices_by_arm(labels, n_rep=1, seed=0))
    assert idx.size == labels.size
    for arm in ("a", "b", "c"):
        source_positions = np.flatnonzero(labels == arm)
        drawn_positions = np.flatnonzero(labels[idx] == arm)
        assert set(idx[drawn_positions]).issubset(set(source_positions))
        assert drawn_positions.size == source_positions.size


def test_bootstrap_preserves_arm_sizes_across_reps(labels):
    original = arm_counts(labels)
    for idx in bootstrap_indices_by_arm(labels, n_rep=25, seed=1):
        assert arm_counts(labels[idx]) == original


def test_bootstrap_deterministic_given_seed(labels):
    seq1 = list(bootstrap_indices_by_arm(labels, 5, seed=123))
    seq2 = list(bootstrap_indices_by_arm(labels, 5, seed=123))
    assert all((a == b).all() for a, b in zip(seq1, seq2, strict=True))
    seq3 = list(bootstrap_indices_by_arm(labels, 5, seed=124))
    assert not all((a == b).all() for a, b in zip(seq1, seq3, strict=True))


def test_bootstrap_resamples_vary(labels):
    seq = list(bootstrap_indices_by_arm(labels, 3, seed=2))
    assert not all((seq[0] == s).all() for s in seq[1:])


def test_permutation_preserves_arm_counts_exactly(labels):
    original = arm_counts(labels)
    for perm in permutation_arm_labels(labels, n_perm=50, seed=7):
        assert arm_counts(perm) == original


def test_permutation_is_shuffled(labels):
    perms = list(permutation_arm_labels(labels, n_perm=20, seed=3))
    assert any((p != labels).any() for p in perms)
    seq1 = list(permutation_arm_labels(labels, 10, seed=9))
    seq2 = list(permutation_arm_labels(labels, 10, seed=9))
    assert all((a == b).all() for a, b in zip(seq1, seq2, strict=True))


def test_arm_counts_helper(labels):
    assert arm_counts(labels) == {"a": 4, "b": 2, "c": 2}


def test_three_arm_structure_end_to_end():
    """90 customers in 3 arms of 30: all resamples keep 30/30/30."""
    rng = np.random.default_rng(4)
    labels = rng.permutation(np.repeat([0, 1, 2], 30))
    for idx in bootstrap_indices_by_arm(labels, 10, seed=5):
        assert np.bincount(labels[idx], minlength=3).tolist() == [30, 30, 30]
    for perm in permutation_arm_labels(labels, 10, seed=6):
        assert np.bincount(perm, minlength=3).tolist() == [30, 30, 30]
