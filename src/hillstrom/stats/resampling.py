"""Resampling: stratified bootstrap indices and three-arm permutation labels.

Both generators are deterministic given a seed and preserve the treatment
structure exactly (bootstrap within arm; permutations with fixed arm counts),
per ANALYSIS_PLAN.md §12.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np


def bootstrap_indices_by_arm(
    arm_labels: np.ndarray, n_rep: int, seed: int
) -> Iterator[np.ndarray]:
    """Yield `n_rep` customer-index resamples, drawn independently within each
    treatment arm (same arm sizes as the original sample).

    Yields one index array of shape (n,) per replication. Deterministic for a
    fixed seed; each replication consumes one draw from a dedicated RNG so
    replication k depends only on replications 0..k-1 (streaming-friendly).
    """
    arm_labels = np.asarray(arm_labels)
    n = arm_labels.size
    rng = np.random.default_rng(seed)
    arm_positions = {a: np.flatnonzero(arm_labels == a) for a in np.unique(arm_labels)}
    for _ in range(n_rep):
        idx = np.empty(n, dtype=np.int64)
        for positions in arm_positions.values():
            draw = rng.integers(0, positions.size, size=positions.size)
            idx[positions] = positions[draw]
        yield idx


def permutation_arm_labels(
    arm_labels: np.ndarray, n_perm: int, seed: int
) -> Iterator[np.ndarray]:
    """Yield `n_perm` random reassignments of the arm labels.

    Each yield is a shuffled copy of the original label array, so exact arm
    counts are preserved in every replication (three-arm randomization
    structure per ANALYSIS_PLAN.md §12).
    """
    arm_labels = np.asarray(arm_labels)
    rng = np.random.default_rng(seed)
    for _ in range(n_perm):
        yield rng.permutation(arm_labels)


def arm_counts(labels: np.ndarray) -> dict:
    """Convenience: label -> count mapping (used by tests and diagnostics)."""
    values, counts = np.unique(np.asarray(labels), return_counts=True)
    return {v.item(): int(c) for v, c in zip(values, counts, strict=True)}
