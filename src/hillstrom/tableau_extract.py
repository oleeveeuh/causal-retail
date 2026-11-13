"""Tableau-ready extracts (ANALYSIS_PLAN.md §23.9): aggregate, contract-checked
CSVs plus a manifest with row counts and SHA-256 checksums.

Contract: no customer-level or identifier fields (only arm/segment-level
aggregates); stable column order; every file's row count recorded and verified;
checksums let a workbook prove which metric version it was built from.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from .config import DB_PATH, RESULTS_DIR
from .dictionary import encode_covariates  # noqa: F401 (feature contract import)

OUT_DIR = RESULTS_DIR / "week3" / "extracts"

BANNED_COLUMNS = {
    "customer_id", "line_text", "history_segment",  # raw/text-level or identifier fields
}

# stable schemas: column order is part of the contract
SCHEMAS: dict[str, list[str]] = {
    "experiment_overview.csv": ["arm", "split", "n", "mean_spend", "visit_rate",
                                "conversion_rate"],
    "treatment_effects.csv": ["outcome", "outcome_role", "contrast", "estimate",
                              "se", "ci_low", "ci_high", "p_value_unadjusted",
                              "p_value_holm", "estimate_per_1000",
                              "relative_effect_vs_comparator", "family"],
    "outcome_hierarchy.csv": ["outcome", "role", "unit", "mde_native",
                              "mde_per_1000", "practical_threshold_native"],
    "segment_effects.csv": ["outcome", "segment", "n", "contrast", "estimate",
                            "ci_low", "ci_high"],
    "policy_comparison.csv": ["policy", "value_spend_per_customer", "spend_ci_low",
                              "spend_ci_high", "incremental_conversion_per_1000",
                              "ess", "treated", "capacity_utilization"],
    "calibration.csv": ["model", "band", "n", "mean_predicted_uplift",
                        "observed_incremental"],
    "cost_sensitivity.csv": ["margin", "contact_cost", "capacity", "preferred_policy",
                             "net_per_customer", "incremental_spend_per_customer"],
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _check_contract(name: str, df: pd.DataFrame) -> None:
    expected = SCHEMAS[name]
    assert list(df.columns) == expected, f"{name}: schema {list(df.columns)} != {expected}"
    banned = set(df.columns) & BANNED_COLUMNS
    assert not banned, f"{name}: banned columns present: {banned}"
    assert not df.empty, f"{name}: empty extract"


def build_extracts() -> dict:
    from .week2 import load_experiment  # reuse the verified loader
    from .week3 import OUT_DIR as W3_DIR

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    load_experiment()
    manifest_rows = []

    # 1. experiment overview: arm x split aggregates
    import duckdb

    conn = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        overview = conn.execute(
            """
            SELECT segment AS arm, split, count(*) AS n,
                   avg(spend) AS mean_spend, avg(visit) AS visit_rate,
                   avg(conversion) AS conversion_rate
            FROM v_experiment_analysis GROUP BY 1, 2 ORDER BY 1, 2
            """
        ).df()
    finally:
        conn.close()
    overview = overview[SCHEMAS["experiment_overview.csv"]]
    _check_contract("experiment_overview.csv", overview)
    overview.to_csv(OUT_DIR / "experiment_overview.csv", index=False)

    # 2. treatment effects (week 2 metrics)
    metrics2 = json.loads((RESULTS_DIR / "week2" / "metrics.json").read_text())
    eff = pd.DataFrame(metrics2["unadjusted"]["contrasts"])
    eff = eff.rename(columns={"estimand_id": "contrast"})
    eff["contrast"] = eff["outcome"] + ":" + eff["contrast"].str.split("__").str[0]
    keep = SCHEMAS["treatment_effects.csv"]
    eff = eff[keep]
    _check_contract("treatment_effects.csv", eff)
    eff.to_csv(OUT_DIR / "treatment_effects.csv", index=False)

    # 3. outcome hierarchy (role + MDE vs threshold)
    rows = []
    registry = {e["estimand_id"]: e for e in metrics2["estimands"]}
    for outcome in ("spend", "visit", "conversion"):
        entry = metrics2["precision_mde"]["mde"][outcome]["mens_vs_control"]
        role = registry[f"mens_vs_control__{outcome}"]["outcome_role"]
        rows.append(
            {
                "outcome": outcome,
                "role": role,
                "unit": registry[f"mens_vs_control__{outcome}"]["reporting_unit"],
                "mde_native": entry["mde_native"],
                "mde_per_1000": entry["mde_per_1000"],
                "practical_threshold_native": entry["practical_threshold_native"],
            }
        )
    hier = pd.DataFrame(rows)[SCHEMAS["outcome_hierarchy.csv"]]
    _check_contract("outcome_hierarchy.csv", hier)
    hier.to_csv(OUT_DIR / "outcome_hierarchy.csv", index=False)

    # 4. segment effects (development data)
    het = json.loads((W3_DIR / "heterogeneity.json").read_text())
    seg_rows = []
    for outcome in ("spend", "visit"):
        for seg, d in het[outcome]["segments"]["segments"].items():
            for contrast in ("mens_vs_control", "womens_vs_control"):
                if contrast in d:
                    seg_rows.append(
                        {
                            "outcome": outcome,
                            "segment": seg,
                            "n": d["n"],
                            "contrast": contrast,
                            "estimate": d[contrast]["estimate"],
                            "ci_low": d[contrast]["ci_low"],
                            "ci_high": d[contrast]["ci_high"],
                        }
                    )
    seg = pd.DataFrame(seg_rows)[SCHEMAS["segment_effects.csv"]]
    _check_contract("segment_effects.csv", seg)
    seg.to_csv(OUT_DIR / "segment_effects.csv", index=False)

    # 5. policy comparison + 6. calibration + 7. cost sensitivity (week 3)
    metrics3 = json.loads((W3_DIR / "metrics.json").read_text())
    point = metrics3["evaluation"]["point_estimates"]
    pol_rows = []
    for name, p in point.items():
        lo, hi = p["spend_dr_ci"]
        pol_rows.append(
            {
                "policy": name,
                "value_spend_per_customer": p["spend_dr"],
                "spend_ci_low": lo,
                "spend_ci_high": hi,
                "incremental_conversion_per_1000": p["conversion_dr"] * 1000,
                "ess": p["ess"],
                "treated": p["allocation"]["treated"],
                "capacity_utilization": p["allocation"]["capacity_utilization"],
            }
        )
    pol_df = pd.DataFrame(pol_rows)[SCHEMAS["policy_comparison.csv"]]
    _check_contract("policy_comparison.csv", pol_df)
    pol_df.to_csv(OUT_DIR / "policy_comparison.csv", index=False)

    cal_rows = []
    for model in ("t_learner", "x_learner"):
        for b in metrics3["evaluation"]["uplift_diagnostics"][model]["calibration_spend"]["bands"]:
            cal_rows.append(
                {
                    "model": model,
                    "band": b["band"],
                    "n": b["n"],
                    "mean_predicted_uplift": b["mean_predicted_uplift"],
                    "observed_incremental": b["observed_incremental"],
                }
            )
    cal = pd.DataFrame(cal_rows)[SCHEMAS["calibration.csv"]]
    _check_contract("calibration.csv", cal)
    cal.to_csv(OUT_DIR / "calibration.csv", index=False)

    cost = pd.DataFrame(metrics3["cost_sensitivity"]["scenarios"])
    cost = cost[SCHEMAS["cost_sensitivity.csv"]]
    _check_contract("cost_sensitivity.csv", cost)
    cost.to_csv(OUT_DIR / "cost_sensitivity.csv", index=False)

    # manifest with row counts + checksums
    for name in SCHEMAS:
        path = OUT_DIR / name
        frame = pd.read_csv(path)
        _check_contract(name, frame)
        manifest_rows.append(
            {
                "file": name,
                "rows": int(len(frame)),
                "columns": list(frame.columns),
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            }
        )
    manifest = {
        "generated": date.today().isoformat(),
        "source_dataset_sha256": (
            "0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece"
        ),
        "no_customer_level_fields": True,
        "granularity": "arm/segment/policy aggregates only",
        "files": manifest_rows,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"extracts written to {OUT_DIR} ({len(manifest_rows)} files, contract-checked)")
    return manifest


if __name__ == "__main__":
    sys.exit(0 if build_extracts() else 1)
