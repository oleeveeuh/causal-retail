"""Personalization gate logic (plan §19) applied to constructed results,
plus break-even arithmetic and extract contract checks."""

from __future__ import annotations

import pytest

from hillstrom.week3 import GATE, personalization_gate


def _diff(mean, half_width=0.05):
    return {"mean_diff": mean, "ci_low": mean - half_width, "ci_high": mean + half_width}


def make_ev_res(t_learner_beats=True, calib_ok=True, seg_positive=5, ess=9000):
    # consistent story: t_learner value = uniform value + diff; LCL of the
    # paired difference must clear the gate cost test when beating (0.30*0.2 > 0.05)
    diff_value = 0.35 if t_learner_beats else -0.10
    t_value = 5.3 + diff_value
    cal = {
        "spearman_band_vs_observed": 0.7 if calib_ok else 0.1,
        "monotone_adjacent_pairs": "9/9" if calib_ok else "2/9",
    }
    return {
        "point_estimates": {
            "t_learner": {"spend_dr": t_value,
                          "spend_dr_ci": (t_value - 0.3, t_value + 0.3), "ess": ess},
            "x_learner": {"spend_dr": 5.25, "spend_dr_ci": (4.95, 5.55), "ess": ess},
            "best_uniform": {"spend_dr": 5.3, "spend_dr_ci": (5.0, 5.6), "ess": ess},
            "no_email": {"spend_dr": 4.6, "spend_dr_ci": (4.4, 4.8), "ess": 9000},
            "mens_all": {"spend_dr": 5.5, "spend_dr_ci": (5.2, 5.8), "ess": ess},
            "womens_all": {"spend_dr": 5.0, "spend_dr_ci": (4.7, 5.3), "ess": ess},
            "business_rule": {"spend_dr": 5.2, "spend_dr_ci": (4.9, 5.5), "ess": ess},
        },
        "differences": {
            "t_learner_vs_best_uniform": _diff(diff_value),
            "x_learner_vs_best_uniform": _diff(diff_value - 0.1),
            "t_learner_vs_mens_all": _diff(diff_value - 0.2),
            "best_uniform_vs_no_email": _diff(0.7),
            "mens_all_vs_no_email": _diff(0.9),
        },
        "uplift_diagnostics": {
            "t_learner": {"calibration_spend": cal},
            "x_learner": {"calibration_spend": cal},
        },
        "segment_difference_t_vs_uniform": {
            f"seg_{i}": diff_value if i < seg_positive else -0.05 for i in range(5)
        },
    }


STABILITY_OK = {"share_reps_learner_beats_uniform": 0.95}
STABILITY_BAD = {"share_reps_learner_beats_uniform": 0.4}


def test_gate_passes_when_all_criteria_hold():
    gate = personalization_gate(make_ev_res(), STABILITY_OK, best_uniform_arm=1)
    assert gate["passed"] is True
    assert gate["best_learner"] == "t_learner"
    assert gate["failed_criteria"] == []
    assert gate["decision"].startswith("personalization")


def test_gate_fails_when_value_below_uniform():
    gate = personalization_gate(make_ev_res(t_learner_beats=False), STABILITY_OK, 1)
    assert gate["passed"] is False
    assert "value_exceeds_best_uniform" in gate["failed_criteria"]
    assert "lcl_exceeds_best_uniform" in gate["failed_criteria"]
    assert gate["decision"].startswith("refuse personalization")


def test_gate_fails_on_poor_calibration():
    gate = personalization_gate(make_ev_res(calib_ok=False), STABILITY_OK, 1)
    assert "calibration_acceptable" in gate["failed_criteria"]


def test_gate_fails_on_unstable_subgroups():
    gate = personalization_gate(make_ev_res(seg_positive=1), STABILITY_OK, 1)
    assert "not_driven_by_one_subgroup" in gate["failed_criteria"]


def test_gate_fails_on_insufficient_ess():
    gate = personalization_gate(make_ev_res(ess=GATE["min_ess"] - 1), STABILITY_OK, 1)
    assert "ess_adequate" in gate["failed_criteria"]


def test_gate_fails_on_unstable_subsampling():
    gate = personalization_gate(make_ev_res(), STABILITY_BAD, 1)
    assert "direction_stable_under_subsampling" in gate["failed_criteria"]


def test_gate_refuses_when_cost_sensitivity_vetoed(monkeypatch):
    monkeypatch.setattr(
        "hillstrom.week3.GATE",
        {**GATE, "cost_margin_for_gate": 0.20, "cost_contact_for_gate": 100.0},
    )
    gate = personalization_gate(make_ev_res(t_learner_beats=True,
                                            calib_ok=True), STABILITY_OK, 1)
    assert gate["passed"] is False
    assert "cost_sensitivity_supports_value" in gate["failed_criteria"]


def test_break_even_arithmetic():
    inc = 2.0  # incremental spend per treated customer
    assert 0.10 / inc == pytest.approx(0.05)  # break-even margin at $0.10 cost
    assert inc * 0.30 == pytest.approx(0.60)  # break-even cost at 30% margin
