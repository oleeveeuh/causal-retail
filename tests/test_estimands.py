"""Estimand registry contract: every planned estimand, exactly once."""

from __future__ import annotations

from hillstrom.estimands import (
    FAMILY_PRIMARY,
    FAMILY_SECONDARY,
    KEY_SECONDARY,
    PRIMARY,
    SECONDARY,
    build_registry,
)


def test_nine_estimands_three_outcomes_three_contrasts():
    registry = build_registry()
    assert len(registry) == 9
    outcomes = sorted({e.outcome for e in registry})
    assert outcomes == ["conversion", "spend", "visit"]
    ids = [e.estimand_id for e in registry]
    assert len(ids) == len(set(ids)) == 9  # each estimand exactly once


def test_outcome_roles_match_plan_hierarchy():
    roles = {e.outcome: e.outcome_role for e in build_registry()}
    assert roles == {
        "spend": PRIMARY,
        "visit": KEY_SECONDARY,
        "conversion": SECONDARY,
    }


def test_multiplicity_families_sized_correctly():
    registry = build_registry()
    primary = [e for e in registry if e.multiplicity_family == FAMILY_PRIMARY]
    secondary = [e for e in registry if e.multiplicity_family == FAMILY_SECONDARY]
    assert len(primary) == 3 and all(e.outcome == "spend" for e in primary)
    assert len(secondary) == 6
    assert {e.outcome for e in secondary} == {"visit", "conversion"}
    assert len(primary) + len(secondary) == 9  # families are exhaustive


def test_all_three_contrasts_present_per_outcome():
    for outcome in ("spend", "visit", "conversion"):
        pairs = {
            (e.treatment_arm, e.comparator_arm)
            for e in build_registry()
            if e.outcome == outcome
        }
        assert pairs == {
            ("Mens E-Mail", "No E-Mail"),
            ("Womens E-Mail", "No E-Mail"),
            ("Mens E-Mail", "Womens E-Mail"),
        }


def test_registry_declares_method_metadata():
    for e in build_registry():
        assert e.estimator.startswith("difference_in_")
        assert e.adjustment == "unadjusted"  # primary inference is unadjusted
        assert e.confidence_interval == "95% two-sided"
        assert "per 1,000" in e.reporting_unit
