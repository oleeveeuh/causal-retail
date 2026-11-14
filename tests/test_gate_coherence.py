"""Gate-coherence contract tests (AMENDMENTS #3).

The Week-3 holdout is consumed, so the shipped gate cannot be re-run as a clean
single-candidate test. These tests specify the protocol any FUTURE evaluation
must satisfy:

1. The gate candidate must be passed in explicitly (preselected on development
   data) -- the gate must never compute it from held-out point estimates.
2. Every gate criterion must be evaluated for that same candidate.
3. The comparator's ranking provenance must be documented.

Tests 1-2 are strict-xfail: they fail against the shipped implementation (which
selects the better of the two learners on held-out DR value; AMENDMENTS #3).
Implementing the protocol makes them pass; strict XPASS then fails the suite,
forcing removal of the marker together with the amendment note. Test 3 is live.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from hillstrom.week3 import GATE, personalization_gate


def _diff(mean: float, half_width: float = 0.05) -> dict:
    return {"mean_diff": mean, "ci_low": mean - half_width, "ci_high": mean + half_width}


def _cal(spearman: float) -> dict:
    mono = "9/9" if spearman >= GATE["min_monotone_adjacent_share"] else "2/9"
    return {"spearman_band_vs_observed": spearman, "monotone_adjacent_pairs": mono}


def _ev_res_mixed() -> dict:
    """X-learner has the higher held-out DR (so the shipped gate would pick it);
    the prespecified candidate t_learner has FAILING calibration. Under a
    coherent single-candidate gate, calibration must fail; under the shipped
    gate it passes because the other learner's calibration is used."""
    point = {
        "t_learner": {"spend_dr": 5.65, "ess": 9000},
        "x_learner": {"spend_dr": 5.85, "ess": 9000},
        "best_uniform": {"spend_dr": 5.30, "ess": 9000},
        "no_email": {"spend_dr": 4.60, "ess": 9000},
        "mens_all": {"spend_dr": 5.50, "ess": 9000},
        "womens_all": {"spend_dr": 5.00, "ess": 9000},
        "business_rule": {"spend_dr": 5.20, "ess": 9000},
    }
    return {
        "point_estimates": point,
        "differences": {
            "t_learner_vs_best_uniform": _diff(0.35),  # LCL 0.30: precision+cost pass
            "x_learner_vs_best_uniform": _diff(0.55),
            "t_learner_vs_mens_all": _diff(0.15),
            "best_uniform_vs_no_email": _diff(0.70),
            "mens_all_vs_no_email": _diff(0.90),
        },
        "uplift_diagnostics": {
            "t_learner": {"calibration_spend": _cal(0.2)},  # FAILS gate threshold
            "x_learner": {"calibration_spend": _cal(0.7)},  # passes
        },
        "segment_difference_t_vs_uniform": {f"seg_{i}": 0.1 for i in range(5)},
    }


STABILITY_OK = {"share_reps_learner_beats_uniform": 0.95}


@pytest.mark.xfail(
    strict=True,
    reason="AMENDMENTS #3: shipped gate derives its candidate from held-out DR; "
    "the protocol requires an explicitly prespecified candidate",
)
def test_gate_candidate_must_be_prespecified_not_selected():
    """Calling the gate without an explicit candidate must be a TypeError."""
    with pytest.raises(TypeError):
        personalization_gate(_ev_res_mixed(), STABILITY_OK, 1)


@pytest.mark.xfail(
    strict=True,
    reason="AMENDMENTS #3: every criterion must be evaluated for the one "
    "prespecified candidate, never for the held-out winner",
)
def test_gate_criteria_all_use_the_prespecified_candidate():
    gate = personalization_gate(
        _ev_res_mixed(), STABILITY_OK, 1, candidate="t_learner"
    )
    assert gate["best_learner"] == "t_learner"
    # the prespecified candidate's OWN (bad) calibration must be what is judged
    assert "calibration_acceptable" in gate["failed_criteria"]
    assert gate["passed"] is False


def test_comparator_ranking_provenance_is_documented():
    """Capacity-constrained "uniform" arms are ranked by the T-learner CATE
    (AMENDMENTS #3): the ranking provenance must be disclosed in the policy
    definition and in the report that describes the held-out comparison."""
    import hillstrom.policies as pol

    doc = pol.build_policy_assignments.__doc__ or ""
    assert "T-learner CATE" in doc, "policy docstring must disclose the ranking"
    report = (
        Path(__file__).resolve().parents[1]
        / "reports"
        / "week3_final_technical_report.md"
    ).read_text()
    assert "CATE-ranked" in report, "report must disclose the comparator ranking"
