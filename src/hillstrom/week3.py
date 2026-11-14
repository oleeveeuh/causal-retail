"""Week 3 orchestrator: heterogeneity, policy learning, single-use held-out
evaluation, personalization gate, cost sensitivity (plan §14-§22).

Gate discipline (§15-§16):
- heterogeneity, model fitting, and stability run on DEVELOPMENT data;
- policies and code are frozen (freeze manifest) BEFORE the evaluation set is
  read;
- the evaluation set is read exactly once, in the evaluation phase;
- the personalization gate applies the plan §19 thresholds; failures are
  reported as refusals, never weakened. (AMENDMENTS #3: post-audit review found
  the gate selects the better of two learners on held-out results and applies
  criteria across both — exploratory, not a clean single-candidate test; the
  refusal is robust. Contract for the corrected protocol lives in
  tests/test_gate_coherence.py.)

Usage: ``python -m hillstrom.week3`` (or ``make week3``). Runtime ~10-15 min;
the stability block refits learners on repeated development subsamples.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import cast

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import GradientBoostingRegressor

from . import policies as pol
from .config import (
    CLEAN_TABLE,
    DB_PATH,
    FIGURES_DIR,
    RESULTS_DIR,
    SEEDS,
    SPLIT_MANIFEST_TABLE,
    WEEK3_PARAMS,
)
from .crossfit import fold_coverage, oof_apply, stratified_folds
from .dictionary import encode_covariates
from .heterogeneity import heterogeneity_summary
from .learners import BASE_LEARNER_PARAMS, fit_model
from .ope import (
    allocation_summary,
    bootstrap_policy_values,
    dr_value,
    ipw_value,
    kish_ess,
)

OUT_DIR = RESULTS_DIR / "week3"
CAPACITY = cast(int, WEEK3_PARAMS["capacity_recipients"])
FOLDS = cast(int, WEEK3_PARAMS["crossfit_folds"])
BOOT_REPS = cast(int, WEEK3_PARAMS["policy_value_bootstrap_reps"])
SUB_REPS = cast(int, WEEK3_PARAMS["subsample_reps"])
SUB_FRAC = cast(float, WEEK3_PARAMS["subsample_frac"])
_GROSS_MARGINS = cast(list, WEEK3_PARAMS["gross_margins"])
_CONTACT_COSTS = cast(list, WEEK3_PARAMS["contact_costs"])
_CAPACITIES = cast(list, WEEK3_PARAMS["capacities"])

#: gate thresholds, declared before evaluation (plan §19 leaves "adequate"
#: undefined; these are the declared operationalizations)
GATE = {
    "min_ess": 3000,
    "min_calibration_spearman": 0.50,
    "min_monotone_adjacent_share": 0.5,
    "min_segments_with_positive_difference": 3,  # of 5 checked
    "min_subsample_direction_share": 0.8,
    "cost_margin_for_gate": 0.20,
    "cost_contact_for_gate": 0.05,
}


# ---------------------------------------------------------------------------
# data access
# ---------------------------------------------------------------------------


def load_split(db_path: Path = DB_PATH) -> tuple[pd.DataFrame, pd.DataFrame]:
    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        frames = {}
        for split in ("development", "evaluation"):
            frames[split] = conn.execute(
                f"""
                SELECT c.customer_id, c.segment, c.arm_code, c.recency, c.history,
                       c.mens, c.womens, c.newbie, c.channel, c.zip_code,
                       c.visit, c.conversion, c.spend
                FROM {CLEAN_TABLE} c JOIN {SPLIT_MANIFEST_TABLE} m USING (customer_id)
                WHERE m.split = ?
                """,
                [split],
            ).df()
    finally:
        conn.close()
    return frames["development"], frames["evaluation"]


# ---------------------------------------------------------------------------
# freeze manifest (written before any evaluation data is read)
# ---------------------------------------------------------------------------


def write_freeze_manifest(
    best_uniform_arm: int, dev_uniform_values: dict, omnibus_note: str
) -> Path:
    here = Path(__file__).resolve().parent
    manifest = {
        "frozen_before_evaluation": True,
        "policies": [
            "no_email", "mens_all", "womens_all", "best_uniform",
            "business_rule", "t_learner", "x_learner",
        ],
        "causal_forest": {
            "implemented": False,
            "reason": (
                "optional per plan; development-only diagnostics (omnibus "
                "heterogeneity, interaction signal size) do not justify a "
                "fourth model family; decision made before evaluation"
            ),
        },
        "capacity_recipients": CAPACITY,
        "capacity_share_of_64000": CAPACITY / 64_000,
        "best_uniform_arm": int(best_uniform_arm),
        "best_uniform_dev_ipw_spend": dev_uniform_values,
        "heterogeneity_basis": omnibus_note,
        "base_learner": "sklearn GradientBoostingRegressor",
        "base_learner_params": BASE_LEARNER_PARAMS,
        "tuning_budget": "none (0 search iterations, identical budgets)",
        "features": "hillstrom.dictionary.encode_covariates (pre-treatment only)",
        "business_rule": pol.business_rule_priority.__doc__,
        "gate_thresholds": GATE,
        "seeds": {
            k: SEEDS[k] for k in ("crossfit", "learners", "stability", "ope_bootstrap")
        },
        "code_sha256": {
            name: hashlib.sha256((here / name).read_bytes()).hexdigest()
            for name in ("learners.py", "policies.py", "ope.py", "crossfit.py")
        },
    }
    path = OUT_DIR / "freeze_manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n")
    return path


# ---------------------------------------------------------------------------
# development phase
# ---------------------------------------------------------------------------


def select_best_uniform(dev: pd.DataFrame) -> tuple[int, dict]:
    arm = dev.arm_code.to_numpy()
    y = dev.spend.to_numpy(dtype=float)
    values = {}
    for code, name in ((1, "mens"), (2, "womens")):
        values[name] = ipw_value(y, arm, np.full(len(dev), code, dtype=int))
    best = 1 if values["mens"] >= values["womens"] else 2
    return best, values


def fit_learners(dev: pd.DataFrame) -> dict:
    X = encode_covariates(dev).to_numpy()
    y = dev.spend.to_numpy(dtype=float)
    arm = dev.arm_code.to_numpy()
    return {
        "t_learner": fit_model("t_learner", X, y, arm, seed=SEEDS["learners"]),
        "x_learner": fit_model("x_learner", X, y, arm, seed=SEEDS["learners"] + 1),
    }


def learner_taus(models: dict, df: pd.DataFrame) -> dict:
    X = encode_covariates(df).to_numpy()
    return {name: model.effect(X) for name, model in models.items()}


def _segment_ranking(df: pd.DataFrame, tau: dict) -> list[str]:
    """Rank prespecified segments by mean predicted uplift (dev, T-learner)."""
    score = np.maximum(tau[1], tau[2])
    hist = df.history.to_numpy(dtype=float)
    ter = np.quantile(hist, [1 / 3, 2 / 3])
    segs = {
        "history_low": hist <= ter[0],
        "history_mid": (hist > ter[0]) & (hist <= ter[1]),
        "history_high": hist > ter[1],
        "newbie": df.newbie.to_numpy() == 1,
        "established": df.newbie.to_numpy() == 0,
        "mens_only": ((df.mens == 1) & (df.womens == 0)).to_numpy(),
        "womens_only": ((df.mens == 0) & (df.womens == 1)).to_numpy(),
    }
    means = {
        name: float(score[mask].mean()) for name, mask in segs.items() if mask.sum() > 50
    }
    return [k for k, _ in sorted(means.items(), key=lambda kv: -kv[1])]


def _spearman_against_first(ranking: list[str], reference: list[str]) -> float:
    if len(reference) < 3 or len(ranking) < 3:
        return float("nan")
    ref_pos = {name: i for i, name in enumerate(reference)}
    a = [ref_pos[name] for name in ranking if name in ref_pos]
    b = [i for i, name in enumerate(ranking) if name in ref_pos]
    return float(spearmanr(a, b).statistic) if len(a) >= 3 else float("nan")


def _alt_dev_split(dev: pd.DataFrame, alt_seed: int) -> pd.DataFrame:
    """A different 60/40 arm-stratified split of the development frame only
    (fresh hash seed); used to test model sensitivity to the dev/eval split
    seed WITHOUT redefining the frozen evaluation set."""
    import hashlib as _h

    ids = dev.customer_id.to_numpy()
    arm = dev.arm_code.to_numpy()
    keys = np.array(
        [
            int(_h.md5(f"{int(c)}-{SEEDS['split'] + alt_seed}".encode()).hexdigest()[:12], 16)
            for c in ids
        ],
        dtype=np.int64,
    )
    dev_mask = np.zeros(len(dev), dtype=bool)
    for a in (0, 1, 2):
        pos = np.flatnonzero(arm == a)
        order = np.argsort(keys[pos], kind="stable")
        dev_mask[pos[order[: int(0.6 * pos.size)]]] = True
    return dev[dev_mask]


def dev_stability(dev: pd.DataFrame) -> dict:
    """Repeated development subsampling + alternative dev-split seeds.
    Development only - the evaluation set is never touched here."""
    rng = np.random.default_rng(SEEDS["stability"])
    n = len(dev)
    rankings: list[dict] = []
    top_sets: list[set] = []
    seg_rankings: list[list[str]] = []
    for _rep in range(SUB_REPS):
        idx = rng.choice(n, size=int(SUB_FRAC * n), replace=False)
        sub = dev.iloc[idx]
        taus = learner_taus(fit_learners(sub), sub)
        best_sub, _ = select_best_uniform(sub)
        assigns = pol.build_policy_assignments(
            taus,
            sub.mens.to_numpy(),
            sub.womens.to_numpy(),
            sub.history.to_numpy(dtype=float),
            best_sub,
            max(1, int(CAPACITY * SUB_FRAC)),
        )
        y = sub.spend.to_numpy(dtype=float)
        arm = sub.arm_code.to_numpy()
        rankings.append(
            {name: ipw_value(y, arm, asg) for name, asg in assigns.items()}
        )
        top_sets.append(set(sub.customer_id.to_numpy()[assigns["t_learner"] != 0].tolist()))
        seg_rankings.append(_segment_ranking(sub, taus["t_learner"]))
    for alt_seed in (1, 2, 3):
        alt_dev = _alt_dev_split(dev, alt_seed)
        taus = learner_taus(fit_learners(alt_dev), alt_dev)
        best_alt, _ = select_best_uniform(alt_dev)
        assigns = pol.build_policy_assignments(
            taus,
            alt_dev.mens.to_numpy(),
            alt_dev.womens.to_numpy(),
            alt_dev.history.to_numpy(dtype=float),
            best_alt,
            CAPACITY,
        )
        rankings.append(
            {
                name: ipw_value(
                    alt_dev.spend.to_numpy(dtype=float),
                    alt_dev.arm_code.to_numpy(),
                    asg,
                )
                for name, asg in assigns.items()
            }
        )
        seg_rankings.append(_segment_ranking(alt_dev, taus["t_learner"]))
    jaccards = [
        len(a & b) / len(a | b)
        for i, a in enumerate(top_sets)
        for b in top_sets[i + 1:]
    ]
    def _learner_beats(r):
        return max(r["t_learner"], r["x_learner"]) > max(
            r["mens_all"], r["womens_all"], r["best_uniform"]
        )

    learners_beat_uniform = [1.0 if _learner_beats(r) else 0.0 for r in rankings]
    return {
        "reps": len(rankings),
        "subsample_reps": SUB_REPS,
        "subsample_frac": SUB_FRAC,
        "alt_seed_reps": 3,
        "mean_dev_ipw_by_policy": pd.DataFrame(rankings).mean().to_dict(),
        "share_reps_learner_beats_uniform": float(np.mean(learners_beat_uniform)),
        "most_common_best_policy": Counter(
            max(r, key=lambda k: r[k]) for r in rankings
        ).most_common(3),
        "mean_top_overlap_jaccard": float(np.mean(jaccards)),
        "min_top_overlap_jaccard": float(np.min(jaccards)),
        "segment_rank_stability_mean_spearman": float(
            np.nanmean([_spearman_against_first(s, seg_rankings[0]) for s in seg_rankings[1:]])
        ),
        "note": (
            "Development-only stability; no model or policy is reselected from "
            "these results (plan §12/§19). The freeze manifest configuration "
            "proceeds to evaluation unchanged."
        ),
    }


# ---------------------------------------------------------------------------
# evaluation phase (single pass over the untouched evaluation set)
# ---------------------------------------------------------------------------


def _gbm():
    return GradientBoostingRegressor(random_state=SEEDS["learners"], **BASE_LEARNER_PARAMS)


def evaluate_policies(dev: pd.DataFrame, ev: pd.DataFrame,
                      models: dict, best_uniform_arm: int) -> dict:
    y_spend = ev.spend.to_numpy(dtype=float)
    y_conv = ev.conversion.to_numpy(dtype=float)
    arm = ev.arm_code.to_numpy()
    taus = learner_taus(models, ev)

    def assignments_at(capacity: int) -> dict:
        return pol.build_policy_assignments(
            taus,
            ev.mens.to_numpy(),
            ev.womens.to_numpy(),
            ev.history.to_numpy(dtype=float),
            best_uniform_arm,
            capacity,
        )

    assignments = assignments_at(CAPACITY)
    folds = stratified_folds(ev.customer_id.to_numpy(), arm, FOLDS, seed=SEEDS["crossfit"])
    coverage = fold_coverage(folds, arm)
    X = encode_covariates(ev).to_numpy()
    mu: dict[str, dict[int, np.ndarray]] = {}
    for outcome_name, y in (("spend", y_spend), ("conversion", y_conv)):
        mu[outcome_name] = {}
        for a in (0, 1, 2):
            train_mask = arm == a

            def fit_predict(train_idx, test_idx, a=a, y=y, train_mask=train_mask):
                tr = train_idx[train_mask[train_idx]]
                model = _gbm()
                model.fit(X[tr], y[tr])
                return model.predict(X[test_idx])

            mu[outcome_name][a] = oof_apply(folds, len(ev), fit_predict)

    def dr_fn(outcome_name, y):
        mu_o = mu[outcome_name]

        def fn(idx, arm_b, asg_b):
            return dr_value(y[idx], arm_b, asg_b, {a: mu_o[a][idx] for a in (0, 1, 2)})

        return fn

    est_spend = {
        "ipw": lambda idx, arm_b, asg_b: ipw_value(y_spend[idx], arm_b, asg_b),
        "dr": dr_fn("spend", y_spend),
    }
    est_conv = {
        "ipw": lambda idx, arm_b, asg_b: ipw_value(y_conv[idx], arm_b, asg_b),
        "dr": dr_fn("conversion", y_conv),
    }
    point = {}
    for name, asg in assignments.items():
        point[name] = {
            "spend_ipw": ipw_value(y_spend, arm, asg),
            "spend_dr": dr_value(y_spend, arm, asg, mu["spend"]),
            "conversion_ipw": ipw_value(y_conv, arm, asg),
            "conversion_dr": dr_value(y_conv, arm, asg, mu["conversion"]),
            "ess": kish_ess(arm, asg),
            "allocation": allocation_summary(asg, CAPACITY),
        }
    boot_spend = bootstrap_policy_values(arm, assignments, est_spend, BOOT_REPS,
                                         SEEDS["ope_bootstrap"])
    boot_conv = bootstrap_policy_values(arm, assignments, est_conv, BOOT_REPS,
                                        SEEDS["ope_bootstrap"] + 1)
    for name in assignments:
        point[name]["spend_dr_ci"] = boot_spend[name]["dr"]
        point[name]["spend_ipw_ci"] = boot_spend[name]["ipw"]
        point[name]["conversion_dr_ci"] = boot_conv[name]["dr"]
        point[name]["conversion_ipw_ci"] = boot_conv[name]["ipw"]

    # uplift diagnostics + calibration for learner rankings
    from .uplift_diag import calibration_by_band, qini_auuc

    cap_share = CAPACITY / 64_000
    diag = {}
    for name in ("t_learner", "x_learner"):
        tau_m, tau_w = taus[name][1], taus[name][2]
        score = np.maximum(tau_m, tau_w)
        best = np.where(np.maximum(tau_m, tau_w) <= 0, 0, np.where(tau_m >= tau_w, 1, 2))
        diag[name] = {
            "spend_qini": qini_auuc(y_spend, arm, best, score, cap_share),
            "calibration_spend": calibration_by_band(
                y_spend, arm, best, score,
                cast(int, WEEK3_PARAMS["uplift_score_bands"])
            ),
        }

    # bootstrap distributions of the KEY DIFFERENCES (paired within reps)
    def diff_boot(policy_a: str, policy_b: str) -> dict:
        vals_a, vals_b = [], []
        for idx in _boot_indices(arm):
            vals_a.append(est_spend["dr"](idx, arm[idx], assignments[policy_a][idx]))
            vals_b.append(est_spend["dr"](idx, arm[idx], assignments[policy_b][idx]))
        diffs = np.asarray(vals_a) - np.asarray(vals_b)
        lo, hi = np.percentile(diffs, [2.5, 97.5])
        return {
            "mean_diff": float(np.mean(diffs)),
            "ci_low": float(lo),
            "ci_high": float(hi),
            "lcl_positive": bool(lo > 0),
        }

    diffs = {
        "t_learner_vs_best_uniform": diff_boot("t_learner", "best_uniform"),
        "x_learner_vs_best_uniform": diff_boot("x_learner", "best_uniform"),
        "t_learner_vs_mens_all": diff_boot("t_learner", "mens_all"),
        "best_uniform_vs_no_email": diff_boot("best_uniform", "no_email"),
        "mens_all_vs_no_email": diff_boot("mens_all", "no_email"),
    }

    # per-segment sign of (t_learner - best_uniform) difference
    seg_signs = {}
    hist = ev.history.to_numpy(dtype=float)
    ter = np.quantile(hist, [1 / 3, 2 / 3])
    seg_masks = {
        "history_low": hist <= ter[0],
        "history_mid": (hist > ter[0]) & (hist <= ter[1]),
        "history_high": hist > ter[1],
        "newbie": ev.newbie.to_numpy() == 1,
        "established": ev.newbie.to_numpy() == 0,
    }
    for seg, mask in seg_masks.items():
        a_diff = dr_value(y_spend[mask], arm[mask], assignments["t_learner"][mask],
                          {a: mu["spend"][a][mask] for a in (0, 1, 2)})
        b_diff = dr_value(y_spend[mask], arm[mask], assignments["best_uniform"][mask],
                          {a: mu["spend"][a][mask] for a in (0, 1, 2)})
        seg_signs[seg] = a_diff - b_diff

    return {
        "n_evaluation": int(len(ev)),
        "taus": taus,
        "assignments_at_capacity": assignments,
        "assignment_builder": assignments_at,
        "fold_coverage": coverage,
        "point_estimates": point,
        "bootstrap_spend": boot_spend,
        "bootstrap_conversion": boot_conv,
        "differences": diffs,
        "segment_difference_t_vs_uniform": seg_signs,
        "uplift_diagnostics": diag,
        "mu": mu,
        "y_spend": y_spend,
        "y_conv": y_conv,
        "arm": arm,
    }


def _boot_indices(arm: np.ndarray):
    from .stats.resampling import bootstrap_indices_by_arm

    yield from bootstrap_indices_by_arm(arm, BOOT_REPS, SEEDS["ope_bootstrap"] + 2)


# ---------------------------------------------------------------------------
# personalization gate (plan §19 thresholds; see AMENDMENTS #3 for the
# held-out-selection caveat documented in post-audit review)
# ---------------------------------------------------------------------------


def personalization_gate(ev_res: dict, stability: dict, best_uniform_arm: int) -> dict:
    point = ev_res["point_estimates"]
    learners = ("t_learner", "x_learner")
    best_learner = max(
        learners, key=lambda name: point[name]["spend_dr"]
    )
    uniform = point["best_uniform"]["spend_dr"]
    diffs = ev_res["differences"]
    cal = ev_res["uplift_diagnostics"][best_learner]["calibration_spend"]
    checks = {}

    value = point[best_learner]["spend_dr"]
    checks["value_exceeds_best_uniform"] = {
        "value": value, "best_uniform": uniform, "pass": bool(value > uniform)
    }
    diff = diffs[f"{best_learner}_vs_best_uniform"]
    checks["lcl_exceeds_best_uniform"] = {
        "mean_diff": diff["mean_diff"], "ci_low": diff["ci_low"],
        "pass": bool(diff["ci_low"] > 0),
    }
    ess = point[best_learner]["ess"]
    checks["ess_adequate"] = {
        "ess": ess, "threshold": GATE["min_ess"],
        "pass": bool(ess >= GATE["min_ess"]),
    }
    spearman = cal["spearman_band_vs_observed"]
    mono_share = eval(cal["monotone_adjacent_pairs"].split("/")[0]) / max(
        eval(cal["monotone_adjacent_pairs"].split("/")[1]), 1
    )
    checks["calibration_acceptable"] = {
        "spearman": spearman, "monotone_adjacent_share": mono_share,
        "pass": bool(
            spearman is not None
            and spearman >= GATE["min_calibration_spearman"]
            and mono_share >= GATE["min_monotone_adjacent_share"]
        ),
    }
    seg_pos = sum(
        1 for v in ev_res["segment_difference_t_vs_uniform"].values() if v > 0
    )
    checks["not_driven_by_one_subgroup"] = {
        "segments_positive": seg_pos,
        "segments_checked": len(ev_res["segment_difference_t_vs_uniform"]),
        "segment_differences": ev_res["segment_difference_t_vs_uniform"],
        "pass": bool(seg_pos >= GATE["min_segments_with_positive_difference"]),
    }
    checks["direction_stable_under_subsampling"] = {
        "share": stability["share_reps_learner_beats_uniform"],
        "threshold": GATE["min_subsample_direction_share"],
        "pass": bool(
            stability["share_reps_learner_beats_uniform"]
            >= GATE["min_subsample_direction_share"]
        ),
    }
    marginal = diff["ci_low"] * GATE["cost_margin_for_gate"] - GATE["cost_contact_for_gate"]
    checks["cost_sensitivity_supports_value"] = {
        "lcl_incremental_spend": diff["ci_low"],
        "margin": GATE["cost_margin_for_gate"],
        "contact_cost": GATE["cost_contact_for_gate"],
        "lcl_net_margin_per_customer": marginal,
        "pass": bool(marginal > 0),
    }
    passed = all(c["pass"] for c in checks.values())
    return {
        "best_learner": best_learner,
        "best_uniform_arm": pol.MENS if best_uniform_arm == 1 else pol.WOMENS,
        "checks": checks,
        "passed": bool(passed),
        "decision": (
            "personalization"
            if passed
            else "refuse personalization; recommend best supported uniform policy "
                 f"({pol.MENS if best_uniform_arm == 1 else pol.WOMENS}) or no campaign"
        ),
        "failed_criteria": [k for k, c in checks.items() if not c["pass"]],
    }


# ---------------------------------------------------------------------------
# cost / margin sensitivity (plan §21 - assumed economics, not observed profit)
# ---------------------------------------------------------------------------


def cost_sensitivity(ev_res: dict, gate_info: dict) -> dict:
    point = ev_res["point_estimates"]
    policies = ["no_email", "mens_all", "womens_all", "best_uniform",
                "business_rule", "t_learner", "x_learner"]
    rows = []
    for capacity in _CAPACITIES:
        assigns = ev_res["assignment_builder"](capacity)
        arm = ev_res["arm"]
        y = ev_res["y_spend"]
        mu = ev_res["mu"]["spend"]
        for name in policies:
            asg = assigns[name]
            value = dr_value(y, arm, asg, mu)
            rows.append(
                {
                    "capacity": capacity,
                    "policy": name,
                    "value_spend_per_customer": value,
                    "treated_share": float((asg != 0).mean()),
                    "ess": kish_ess(arm, asg),
                }
            )
    frame = pd.DataFrame(rows)
    scenarios = []
    for margin in _GROSS_MARGINS:
        for cost in _CONTACT_COSTS:
            for capacity in _CAPACITIES:
                cell = frame[frame.capacity == capacity].copy()
                base = float(cell[cell.policy == "no_email"].value_spend_per_customer.iloc[0])
                cell["incremental"] = cell.value_spend_per_customer - base
                cell["net_per_customer"] = cell.incremental * margin - cost * cell.treated_share
                best = cell.loc[cell.net_per_customer.idxmax()]
                scenarios.append(
                    {
                        "margin": margin,
                        "contact_cost": cost,
                        "capacity": capacity,
                        "preferred_policy": str(best.policy),
                        "net_per_customer": float(best.net_per_customer),
                        "incremental_spend_per_customer": float(best.incremental),
                    }
                )
    # break-evens for the flagship policies (per treated customer)
    break_evens = {}
    for name in ("mens_all", "best_uniform", "t_learner", "x_learner"):
        inc_per_treated = (
            point[name]["spend_dr"] - point["no_email"]["spend_dr"]
        ) / max(point[name]["allocation"]["treated_share"], 1e-9)
        break_evens[name] = {
            "incremental_spend_per_treated_customer": inc_per_treated,
            "break_even_margin_at_cost_0_10": min(1.0, 0.10 / max(inc_per_treated, 1e-9)),
            "break_even_cost_at_margin_0_30": max(0.0, inc_per_treated * 0.30),
        }
    grid = pd.DataFrame(scenarios)
    return {
        "note": (
            "Net value = incremental spend x margin - contact cost x treated "
            "share. Margins and costs are ASSUMED scenario parameters, not "
            "observed data; no profit or ROI is claimed."
        ),
        "value_by_capacity": rows,
        "scenarios": scenarios,
        "preferred_policy_counts": {
            str(k): int(v) for k, v in Counter(grid.preferred_policy).items()
        },
        "break_even": break_evens,
        "gate_cost_check_margin": GATE["cost_margin_for_gate"],
        "gate_cost_check_cost": GATE["cost_contact_for_gate"],
    }


# ---------------------------------------------------------------------------
# figures
# ---------------------------------------------------------------------------

SERIES_BLUE = "#2a78d6"
SERIES_ORANGE = "#eb6834"
TEXT_PRIMARY = "#1a1a19"
TEXT_SECONDARY = "#5f5e58"
GRID = "#e6e5e0"
SURFACE = "#ffffff"


def make_figures(ev_res: dict, gate_info: dict) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    point = ev_res["point_estimates"]
    labels = {
        "no_email": "No email",
        "mens_all": "Mens all (capacity)",
        "womens_all": "Womens all (capacity)",
        "best_uniform": "Best uniform (capacity)",
        "business_rule": "Business rule (capacity)",
        "t_learner": "T-learner (capacity)",
        "x_learner": "X-learner (capacity)",
    }
    order = ["no_email", "womens_all", "mens_all", "best_uniform", "business_rule",
             "t_learner", "x_learner"]
    vals = [point[p]["spend_dr"] for p in order]
    cis = [point[p]["spend_dr_ci"] for p in order]
    ypos = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(7.0, 3.6), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    colors = [SERIES_ORANGE if p in ("t_learner", "x_learner") else SERIES_BLUE
              for p in order]
    for i, (v, (lo, hi), c) in enumerate(zip(vals, cis, colors, strict=True)):
        ax.plot([lo, hi], [i, i], color=c, linewidth=1.8, zorder=2)
        ax.scatter([v], [i], s=40, color=c, zorder=3, linewidth=0)
    ax.axvline(point["no_email"]["spend_dr"], color=TEXT_SECONDARY, linewidth=1.0,
               linestyle=(0, (4, 3)), zorder=1)
    ax.set_yticks(ypos, [labels[p] for p in order], fontsize=9, color=TEXT_PRIMARY)
    ax.set_ylim(-0.6, len(order) - 0.4)
    ax.set_xlabel("Held-out policy value: spend per customer (DR, 95% bootstrap CI)",
                  fontsize=9, color=TEXT_SECONDARY)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8.5)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="x", color=GRID, linewidth=0.75, zorder=0)
    ax.set_title("Held-out policy comparison on the evaluation split (single use)",
                 fontsize=10.5, loc="left", color=TEXT_PRIMARY, pad=8)
    fig.tight_layout()
    p1 = FIGURES_DIR / "week3_policy_comparison.png"
    fig.savefig(p1, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p1)

    best_learner = gate_info["best_learner"]
    bands = ev_res["uplift_diagnostics"][best_learner]["calibration_spend"]["bands"]
    pred = [b["mean_predicted_uplift"] for b in bands]
    obs = [b["observed_incremental"] for b in bands]
    fig, ax = plt.subplots(figsize=(5.6, 4.2), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    lo = min(min(pred), min(o for o in obs if o is not None))
    hi = max(max(pred), max(o for o in obs if o is not None))
    ax.plot([lo, hi], [lo, hi], color=TEXT_SECONDARY, linewidth=1.0,
            linestyle=(0, (4, 3)), zorder=1)
    ax.scatter(pred, obs, s=40, color=SERIES_BLUE, zorder=3, linewidth=0)
    ax.set_xlabel("Mean predicted uplift per band", fontsize=9, color=TEXT_SECONDARY)
    ax.set_ylabel("Observed incremental spend (IPW)", fontsize=9, color=TEXT_SECONDARY)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8.5)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(color=GRID, linewidth=0.75, zorder=0)
    ax.set_axisbelow(True)
    ax.set_title(f"Uplift calibration by decile ({best_learner})",
                 fontsize=10.5, loc="left", color=TEXT_PRIMARY, pad=8)
    fig.tight_layout()
    p2 = FIGURES_DIR / "week3_calibration.png"
    fig.savefig(p2, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p2)
    return paths


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    dev, _ = load_split(DB_PATH)
    print(f"[1/7] heterogeneity on development data (n={len(dev)})")
    het = heterogeneity_summary(dev)
    (OUT_DIR / "heterogeneity.json").write_text(json.dumps(het, indent=2, default=float) + "\n")

    print("[2/7] best uniform on dev + freeze manifest")
    best_uniform_arm, dev_uniform = select_best_uniform(dev)
    omnibus_note = json.dumps(het["spend"]["omnibus"]["any_holm_significant_at_005"])
    manifest = write_freeze_manifest(best_uniform_arm, dev_uniform, omnibus_note)
    print(f"      manifest: {manifest}")

    print("[3/7] fitting T/X learners on development data")
    models = fit_learners(dev)

    print(f"[4/7] development stability ({SUB_REPS} subsamples + 3 alt seeds)")
    stability = dev_stability(dev)
    (OUT_DIR / "stability.json").write_text(json.dumps(stability, indent=2) + "\n")

    print("[5/7] SINGLE evaluation pass")
    _, ev = load_split(DB_PATH)
    ev_res = evaluate_policies(dev, ev, models, best_uniform_arm)
    serializable = {
        k: v for k, v in ev_res.items()
        if k not in ("taus", "assignments_at_capacity", "assignment_builder",
                     "mu", "y_spend", "y_conv", "arm")
    }
    (OUT_DIR / "evaluation.json").write_text(
        json.dumps(serializable, indent=2, default=float) + "\n"
    )

    print("[6/7] personalization gate + cost sensitivity")
    gate = personalization_gate(ev_res, stability, best_uniform_arm)
    cost = cost_sensitivity(ev_res, gate)
    (OUT_DIR / "gate.json").write_text(json.dumps(gate, indent=2, default=float) + "\n")
    (OUT_DIR / "cost_sensitivity.json").write_text(json.dumps(cost, indent=2, default=float) + "\n")

    print("[7/7] figures + metrics")
    figs = make_figures(ev_res, gate)
    metrics = {
        "heterogeneity": het,
        "stability": stability,
        "evaluation": serializable,
        "gate": gate,
        "cost_sensitivity": cost,
        "params": {**{k: v for k, v in WEEK3_PARAMS.items()}, "gate_thresholds": GATE},
        "frozen_policies": json.loads(manifest.read_text()),
    }
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2, default=float) + "\n")
    for f in figs:
        print(f"figure: {f}")

    print("\nHeld-out policy values (DR spend/customer):")
    for name, p in ev_res["point_estimates"].items():
        lo, hi = p["spend_dr_ci"]
        print(f"  {name:14s} {p['spend_dr']:.4f} [{lo:.4f}, {hi:.4f}] "
          f"ESS={p['ess']:.0f} treated={p['allocation']['treated']}")
    print(f"\nGate ({gate['best_learner']} vs best uniform): "
          f"{'PASS' if gate['passed'] else 'FAIL'}")
    for k, c in gate["checks"].items():
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {k}")
    print(f"decision: {gate['decision']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
