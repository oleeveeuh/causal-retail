"""Estimand registry (ANALYSIS_PLAN.md §4-§6).

Machine-readable declaration of every planned contrast, its outcome role,
estimator, adjustment method, interval, multiplicity family, and reporting
unit. The registry is the contract the confirmatory analysis implements;
tests verify each planned estimand appears exactly once.

Note on adjustment methods: unadjusted difference-in-means/proportions is the
primary estimator; regression-adjusted (ANCOVA, fully interacted) and
CUPED-adjusted versions of the same estimands are prespecified supplements
(§11). Registry entries pin the estimator used for headline inference.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

PRIMARY = "primary"
KEY_SECONDARY = "key_secondary"
SECONDARY = "secondary"

FAMILY_PRIMARY = "primary_family"        # 3 spend contrasts, Holm-corrected
FAMILY_SECONDARY = "secondary_family"    # 6 visit+conversion contrasts, Holm-corrected

CONTROL = "No E-Mail"
MENS = "Mens E-Mail"
WOMENS = "Womens E-Mail"

OUTCOMES = {
    "spend": {"role": PRIMARY, "kind": "mean", "unit": "dollars per customer"},
    "visit": {"role": KEY_SECONDARY, "kind": "proportion", "unit": "proportion (rate)"},
    "conversion": {"role": SECONDARY, "kind": "proportion", "unit": "proportion (rate)"},
}

#: contrast key -> (treatment arm, control arm, direction label)
CONTRASTS = {
    "mens_vs_control": (MENS, CONTROL),
    "womens_vs_control": (WOMENS, CONTROL),
    "mens_vs_womens": (MENS, WOMENS),
}


@dataclass(frozen=True)
class Estimand:
    estimand_id: str
    outcome: str
    outcome_role: str
    treatment_arm: str
    comparator_arm: str
    estimator: str
    adjustment: str
    confidence_interval: str
    multiplicity_family: str
    reporting_unit: str


def build_registry() -> list[Estimand]:
    """The 9 planned estimands: 3 outcomes x 3 contrasts, each exactly once."""
    registry: list[Estimand] = []
    for outcome, spec in OUTCOMES.items():
        for contrast_id, (arm, comparator) in CONTRASTS.items():
            estimator = (
                "difference_in_means_welch"
                if spec["kind"] == "mean"
                else "difference_in_proportions_wald"
            )
            registry.append(
                Estimand(
                    estimand_id=f"{contrast_id}__{outcome}",
                    outcome=outcome,
                    outcome_role=spec["role"],
                    treatment_arm=arm,
                    comparator_arm=comparator,
                    estimator=estimator,
                    adjustment="unadjusted",
                    confidence_interval="95% two-sided",
                    multiplicity_family=(
                        FAMILY_PRIMARY if outcome == "spend" else FAMILY_SECONDARY
                    ),
                    reporting_unit=(
                        "dollars per customer (also per 1,000 customers)"
                        if outcome == "spend"
                        else "percentage points (also per 1,000 customers)"
                    ),
                )
            )
    return registry


def registry_rows() -> list[dict]:
    return [asdict(e) for e in build_registry()]


def to_json(path) -> None:
    path.write_text(json.dumps(registry_rows(), indent=2) + "\n")
