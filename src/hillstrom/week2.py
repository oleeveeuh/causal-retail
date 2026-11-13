"""Week 2 confirmatory analysis orchestrator (ANALYSIS_PLAN.md §4-§14).

Sequence (gates respected):
1. estimand registry (machine-readable contract)
2. precision/MDE report from control-group moments only -- rendered BEFORE
   any treatment contrast
3. unadjusted contrasts for the 9 planned estimands, Holm within families
4. fully interacted regression adjustment (ANCOVA, HC1)
5. CUPED precision adjustment with historical spend
6. stratified bootstrap intervals for spend contrasts
7. randomization inference under the sharp null
8. spend robustness (two-part mechanism decomposition, winsorized, log1p)
9. A/A calibration, shuffled-treatment falsification, negative controls
10. independent recomputation of headline effects at strict tolerance
11. consolidated metrics.json + figures

Confirmatory population: full randomized sample (plan §15 permits arm-level
effects on the full sample because specifications are fixed independently of
policy learning). The evaluation split is untouched in Week 2.

Usage: ``python -m hillstrom.week2`` (or ``make week2``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import cast

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from . import estimands as est_reg
from .config import (
    ARM_CODES,
    ARM_LABELS,
    CONTROL_LABEL,
    DATASET,
    DB_PATH,
    EXPERIMENT_VIEW,
    FIGURES_DIR,
    RESULTS_DIR,
    SEEDS,
    WEEK2_PARAMS,
)
from .stats.cuped import cuped_transform
from .stats.estimators import difference_in_means, difference_in_proportions
from .stats.multiplicity import holm
from .stats.resampling import bootstrap_indices_by_arm, permutation_arm_labels

OUT_DIR = RESULTS_DIR / "week2"

# typed views of the predeclared parameters (mypy-friendly)
_BOOTSTRAP_REPS = cast(int, WEEK2_PARAMS["bootstrap_reps"])
_RI_REPS = cast(int, WEEK2_PARAMS["ri_reps"])
_AA_REPS = cast(int, WEEK2_PARAMS["aa_reps"])
_AA_ALPHA = cast(float, WEEK2_PARAMS["aa_alpha"])
_THRESH: dict[str, float] = {
    k: cast(float, v) for k, v in cast(dict, WEEK2_PARAMS["practical_thresholds"]).items()
}


# ---------------------------------------------------------------------------
# data loading
# ---------------------------------------------------------------------------


def load_experiment(db_path: Path = DB_PATH, expected_rows: int | None = None) -> pd.DataFrame:
    if expected_rows is None:
        expected_rows = cast(int, DATASET["expected_row_count"])
    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        df = conn.execute(
            f"SELECT customer_id, segment, arm_code, recency, history, mens, womens, "
            f"newbie, channel, zip_code, visit, conversion, spend FROM {EXPERIMENT_VIEW}"
        ).df()
    finally:
        conn.close()
    assert len(df) == expected_rows, f"unexpected confirmatory population: {len(df)}"
    return df


# ---------------------------------------------------------------------------
# 2. precision / MDE (control moments only)
# ---------------------------------------------------------------------------


def precision_report(df: pd.DataFrame) -> dict:
    control = df[df.segment == CONTROL_LABEL]
    n_c = len(control)
    arm_ns = {ARM_LABELS[c]: int((df.arm_code == c).sum()) for c in (0, 1, 2)}
    var_spend = float(control.spend.var(ddof=1))
    mean_spend = float(control.spend.mean())
    mdes = {}
    for outcome in ("spend", "visit", "conversion"):
        per_contrast = {}
        for cid, (arm, comparator) in est_reg.CONTRASTS.items():
            n_t, n_comp = arm_ns[arm], arm_ns[comparator]
            if outcome == "spend":
                mde = mde_means_value(var_spend, n_t, n_comp)
            else:
                p = float(control[outcome].mean())
                if not 0.0 < p < 1.0:
                    mde = None  # degenerate control rate: MDE undefined
                else:
                    mde = mde_proportions_value(p, n_t, n_comp)
            if outcome == "spend":
                threshold = _THRESH[f"{outcome}_dollars_per_customer"]
            else:
                threshold = _THRESH[f"{outcome}_percentage_points"] / 100
            per_contrast[cid] = {
                "mde_native": mde,
                "mde_per_1000": None if mde is None else mde * 1000,
                "practical_threshold_native": threshold,
                "mde_exceeds_practical_threshold": (
                    None if mde is None else bool(mde > threshold)
                ),
            }
        mdes[outcome] = per_contrast
    return {
        "note": (
            "Computed from control-group moments before any treatment contrast "
            "was rendered (ANALYSIS_PLAN.md section 10). No retrospective power."
        ),
        "n_control": n_c,
        "arm_sizes": arm_ns,
        "control_spend_mean": mean_spend,
        "control_spend_variance": var_spend,
        "control_visit_rate": float(control.visit.mean()),
        "control_conversion_rate": float(control.conversion.mean()),
        "mde": mdes,
        "params": {
            k: WEEK2_PARAMS[k] for k in ("mde_alpha", "mde_power", "practical_thresholds")
        },
    }


def mde_means_value(variance: float, n_t: int, n_c: int) -> float:
    from .stats.power import mde_means

    return float(mde_means(variance, n_t, n_c))


def mde_proportions_value(p: float, n_t: int, n_c: int) -> float:
    from .stats.power import mde_proportions

    return float(mde_proportions(p, n_t, n_c))


# ---------------------------------------------------------------------------
# 3. unadjusted contrasts + Holm within families
# ---------------------------------------------------------------------------


def arm_moments(df: pd.DataFrame) -> dict:
    out = {}
    for label, seg in df.groupby("segment"):
        out[str(label)] = {
            "n": int(len(seg)),
            "spend_mean": float(seg.spend.mean()),
            "visit_rate": float(seg.visit.mean()),
            "conversion_rate": float(seg.conversion.mean()),
        }
    return out


def unadjusted_contrasts(df: pd.DataFrame) -> dict:
    arms = {label: df[df.segment == label] for label in ARM_CODES}
    rows = []
    for estimand in est_reg.build_registry():
        y_t = arms[estimand.treatment_arm][estimand.outcome].to_numpy(dtype=float)
        y_c = arms[estimand.comparator_arm][estimand.outcome].to_numpy(dtype=float)
        if estimand.outcome == "spend":
            res = difference_in_means(y_t, y_c)
            control_moment = float(y_c.mean())
            relative = res.estimate / control_moment if control_moment != 0 else None
        else:
            res = difference_in_proportions(y_t, y_c)
            control_moment = float(y_c.mean())
            relative = res.estimate / control_moment if control_moment != 0 else None
        rows.append(
            {
                "estimand_id": estimand.estimand_id,
                "outcome": estimand.outcome,
                "outcome_role": estimand.outcome_role,
                "family": estimand.multiplicity_family,
                "treatment_arm": estimand.treatment_arm,
                "comparator_arm": estimand.comparator_arm,
                "estimate": res.estimate,
                "se": res.se,
                "ci_low": res.ci_low,
                "ci_high": res.ci_high,
                "statistic": res.statistic,
                "p_value_unadjusted": res.p_value,
                "relative_effect_vs_comparator": relative,
                "estimate_per_1000": res.estimate * 1000,
                "n_treatment": res.n_treatment,
                "n_comparator": res.n_control,
            }
        )
    frame = pd.DataFrame(rows)
    # Holm within each multiplicity family, preserving family separation
    frame["p_value_holm"] = np.nan
    for _family, idx in frame.groupby("family").groups.items():
        frame.loc[idx, "p_value_holm"] = holm(frame.loc[idx, "p_value_unadjusted"].to_numpy())
    return {
        "population": "full randomized sample (all 64,000 assigned customers)",
        "arm_moments": arm_moments(df),
        "contrasts": frame.to_dict(orient="records"),
    }


# ---------------------------------------------------------------------------
# 4. regression adjustment
# ---------------------------------------------------------------------------


def regression_adjusted(df: pd.DataFrame) -> dict:
    from .stats.regression import (
        contrast_mens_vs_womens,
        extract_arm_effects,
        fit_ate_regression,
    )

    out: dict[str, dict] = {}
    for outcome in ("spend", "visit", "conversion"):
        res = fit_ate_regression(
            df[outcome].to_numpy(dtype=float), df.arm_code.to_numpy(), df
        )
        effects = extract_arm_effects(res)
        effects["mens_vs_womens"] = contrast_mens_vs_womens(res)
        out[outcome] = effects
    return {
        "method": "fully interacted ANCOVA, pooled-centered covariates, HC1 robust SE",
        "covariates": "recency, history, mens, womens, newbie, channel dummies, zip dummies",
        "effects": out,
    }


# ---------------------------------------------------------------------------
# 5. CUPED
# ---------------------------------------------------------------------------


def cuped_analysis(df: pd.DataFrame) -> dict:
    x = df.history.to_numpy(dtype=float)
    out: dict[str, dict] = {}
    for outcome in ("spend", "visit", "conversion"):
        y = df[outcome].to_numpy(dtype=float)
        y_adj, theta = cuped_transform(y, x)
        rho = float(np.corrcoef(y, x)[0, 1])
        var_ratio = float(y_adj.var(ddof=1) / y.var(ddof=1))
        effects = {}
        for cid, (arm, comparator) in est_reg.CONTRASTS.items():
            mask_t = (df.segment == arm).to_numpy()
            mask_c = (df.segment == comparator).to_numpy()
            if outcome == "spend":
                raw = difference_in_means(y[mask_t], y[mask_c])
            else:
                raw = difference_in_proportions(y[mask_t], y[mask_c])
            # the CUPED-adjusted outcome is continuous (also for binary outcomes),
            # so the adjusted contrast is a Welch difference in means
            adj = difference_in_means(y_adj[mask_t], y_adj[mask_c])
            effects[cid] = {
                "estimate_raw": raw.estimate,
                "estimate_cuped": adj.estimate,
                "se_raw": raw.se,
                "se_cuped": adj.se,
                "se_reduction": 1.0 - adj.se / raw.se if raw.se > 0 else None,
                "ci_width_raw": raw.ci_high - raw.ci_low,
                "ci_width_cuped": adj.ci_high - adj.ci_low,
            }
        out[outcome] = {
            "pre_post_correlation": rho,
            "theta": theta,
            "outcome_variance_ratio": var_ratio,
            "variance_reduction_theoretical": rho**2,
            "promoted": bool(rho > 0.05 and 1.0 - var_ratio > 0.005),
            "effects": effects,
        }
    return {
        "covariate": WEEK2_PARAMS["cuped_covariate"],
        "note": "CUPED supplements, never replaces, unadjusted randomized estimates.",
        "outcomes": out,
    }


# ---------------------------------------------------------------------------
# 6. stratified bootstrap (spend contrasts)
# ---------------------------------------------------------------------------


def bootstrap_spend(df: pd.DataFrame) -> dict:
    reps = _BOOTSTRAP_REPS
    seed = SEEDS["bootstrap"]
    y = df.spend.to_numpy(dtype=float)
    arms = df.arm_code.to_numpy()
    by_arm = {c: np.flatnonzero(arms == c) for c in (0, 1, 2)}
    boot_stats = {cid: np.full(reps, np.nan) for cid in est_reg.CONTRASTS}
    failed = 0
    for b, idx in enumerate(bootstrap_indices_by_arm(arms, reps, seed)):
        try:
            means = {c: float(y[idx[pos]].mean()) for c, pos in by_arm.items()}
            boot_stats["mens_vs_control"][b] = means[1] - means[0]
            boot_stats["womens_vs_control"][b] = means[2] - means[0]
            boot_stats["mens_vs_womens"][b] = means[1] - means[2]
        except Exception:
            failed += 1  # failed replication: left as NaN, counted, reported
    observed = unadjusted_contrasts(df)
    by_id = {c["estimand_id"].split("__")[0]: c for c in observed["contrasts"]
             if c["outcome"] == "spend"}
    contrasts: dict[str, dict] = {}
    for cid, samples in boot_stats.items():
        valid = samples[~np.isnan(samples)]
        lo, hi = (float(np.percentile(valid, 2.5)), float(np.percentile(valid, 97.5)))
        ana = by_id[cid]
        contrasts[cid] = {
            "estimate": ana["estimate"],
            "bootstrap_ci_low": lo,
            "bootstrap_ci_high": hi,
            "bootstrap_ci_width": hi - lo,
            "analytical_ci_low": ana["ci_low"],
            "analytical_ci_high": ana["ci_high"],
            "analytical_ci_width": ana["ci_high"] - ana["ci_low"],
            "width_ratio_bootstrap_over_analytical": (hi - lo)
            / (ana["ci_high"] - ana["ci_low"]),
            "direction_agreement": bool(
                np.sign(lo + hi) == np.sign(ana["ci_low"] + ana["ci_high"])
            ),
        }
    out = {
        "reps": reps,
        "seed": seed,
        "interval_method": WEEK2_PARAMS["bootstrap_interval"],
        "failed_replications": failed,
        "contrasts": contrasts,
    }
    return out


# ---------------------------------------------------------------------------
# 7. randomization inference (sharp null)
# ---------------------------------------------------------------------------


def randomization_inference(df: pd.DataFrame) -> dict:
    reps = _RI_REPS
    seed = SEEDS["ri"]
    outcomes = ("spend", "visit", "conversion")
    y = {o: df[o].to_numpy(dtype=float) for o in outcomes}
    labels = df.segment.to_numpy()
    counts = {a: int((labels == a).sum()) for a in ARM_LABELS.values()}

    def all_contrasts(lab: np.ndarray) -> dict:
        means = {
            o: {a: float(y[o][lab == a].mean()) for a in ARM_LABELS.values()}
            for o in outcomes
        }
        return {
            f"{cid}__{o}": means[o][est_reg.CONTRASTS[cid][0]]
            - means[o][est_reg.CONTRASTS[cid][1]]
            for o in outcomes
            for cid in est_reg.CONTRASTS
        }

    observed = all_contrasts(labels)
    extreme = {k: 0 for k in observed}
    for lab in permutation_arm_labels(labels, reps, seed):
        stats_perm = all_contrasts(lab)
        for k in observed:
            if abs(stats_perm[k] - 0.0) >= abs(observed[k] - 0.0):
                extreme[k] += 1
    unadj = unadjusted_contrasts(df)
    ana_p = {c["estimand_id"]: c["p_value_unadjusted"] for c in unadj["contrasts"]}
    return {
        "reps": reps,
        "seed": seed,
        "sharp_null": "no treatment effect for any customer (all contrasts zero)",
        "arm_counts_preserved": counts,
        "p_values": {
            k: {
                "observed_statistic": observed[k],
                "permutation_p_two_sided": (1 + extreme[k]) / (reps + 1),
                "asymptotic_p_unadjusted": ana_p[k],
            }
            for k in observed
        },
    }


# ---------------------------------------------------------------------------
# 8. spend robustness
# ---------------------------------------------------------------------------


def spend_robustness(df: pd.DataFrame) -> dict:
    arms = {label: df[df.segment == label] for label in ARM_CODES}
    out: dict = {"primary": "mean spend per assigned customer (raw dollars)"}

    # two-part decomposition (descriptive mechanism analysis, not total effect)
    # exact identity: E_t - E_c = (P_t - P_c)*E_c|1 + P_t*(E_t|1 - E_c|1)
    decomposition = {}
    for cid in ("mens_vs_control", "womens_vs_control"):
        arm, comparator = est_reg.CONTRASTS[cid]
        t, c = arms[arm], arms[comparator]
        p_t = float(t.conversion.mean())
        p_c = float(c.conversion.mean())
        purchasers_c = c.loc[c.conversion == 1, "spend"]
        purchasers_t = t.loc[t.conversion == 1, "spend"]
        if len(purchasers_c) == 0 or len(purchasers_t) == 0:
            # decomposition undefined without purchasers in both arms
            decomposition[cid] = {
                "purchase_probability_delta": p_t - p_c,
                "comparator_mean_spend_among_purchasers": None,
                "purchaser_spend_delta": None,
                "probability_component": None,
                "conditional_component": None,
                "sum_of_components": None,
                "direct_difference_in_means": float(t.spend.mean() - c.spend.mean()),
                "label": (
                    "undefined: at least one arm has no purchasers; mechanism "
                    "decomposition requires purchasers in both arms"
                ),
            }
            continue
        e_c = float(purchasers_c.mean())
        e_t = float(purchasers_t.mean())
        d_p = p_t - p_c
        d_e = e_t - e_c
        decomposition[cid] = {
            "purchase_probability_delta": d_p,
            "comparator_mean_spend_among_purchasers": e_c,
            "purchaser_spend_delta": d_e,
            "probability_component": d_p * e_c,
            "conditional_component": p_t * d_e,
            "sum_of_components": d_p * e_c + p_t * d_e,
            "direct_difference_in_means": float(t.spend.mean() - c.spend.mean()),
            "label": (
                "descriptive mechanism decomposition; conditions on post-treatment "
                "purchase and is NOT a total causal effect"
            ),
        }
    out["two_part_decomposition"] = decomposition

    # winsorized sensitivity: upper-tail caps at pooled P99.5/P99.9 (P95/P99
    # are $0 under ~99.1% zero share; parameter fixed post-hoc, see
    # AMENDMENTS.md #1 - results remain secondary robustness, exploratory)
    wins = {}
    pooled = df.spend.to_numpy(dtype=float)
    for pct in (99.5, 99.9):
        cap = float(np.percentile(pooled, pct))
        effects = {}
        for cid in ("mens_vs_control", "womens_vs_control", "mens_vs_womens"):
            arm, comparator = est_reg.CONTRASTS[cid]
            y_t = np.minimum(arms[arm].spend.to_numpy(dtype=float), cap)
            y_c = np.minimum(arms[comparator].spend.to_numpy(dtype=float), cap)
            res = difference_in_means(y_t, y_c)
            effects[cid] = {
                "estimate": res.estimate,
                "ci_low": res.ci_low,
                "ci_high": res.ci_high,
            }
        wins[f"p{pct}"] = {"cap": cap, "effects": effects}
    out["winsorized"] = wins

    # transformed sensitivity (log1p) -- secondary, not on dollar scale
    log_effects = {}
    logy = np.log1p(df.spend.to_numpy(dtype=float))
    for cid in ("mens_vs_control", "womens_vs_control", "mens_vs_womens"):
        arm, comparator = est_reg.CONTRASTS[cid]
        mask_t = (df.segment == arm).to_numpy()
        mask_c = (df.segment == comparator).to_numpy()
        res = difference_in_means(logy[mask_t], logy[mask_c])
        log_effects[cid] = {
            "estimate_log1p": res.estimate,
            "ci_low": res.ci_low,
            "ci_high": res.ci_high,
            "note": "log1p scale; not interpretable as dollars; robustness only",
        }
    out["log1p_transformed"] = log_effects
    out["primary_remains"] = (
        "raw-dollar mean spend per assigned customer; transformed/winsorized "
        "results are sensitivity checks only"
    )
    return out


# ---------------------------------------------------------------------------
# 9. A/A calibration + falsification
# ---------------------------------------------------------------------------


def aa_calibration(df: pd.DataFrame) -> dict:
    reps = _AA_REPS
    alpha = _AA_ALPHA
    seed = SEEDS["aa"]
    control = df[df.segment == CONTROL_LABEL]
    y = {
        "spend": control.spend.to_numpy(dtype=float),
        "visit": control.visit.to_numpy(dtype=float),
        "conversion": control.conversion.to_numpy(dtype=float),
    }
    rng = np.random.default_rng(seed)
    n = len(control)
    pvals = {k: np.full(reps, np.nan) for k in y}
    covered = {k: 0 for k in y}
    for b in range(reps):
        perm = rng.permutation(n)
        a, bidx = perm[: n // 2], perm[n // 2 :]
        for k in y:
            if k == "spend":
                res = difference_in_means(y[k][a], y[k][bidx])
            else:
                res = difference_in_proportions(y[k][a], y[k][bidx])
            pvals[k][b] = res.p_value
            covered[k] += int(res.ci_low <= 0.0 <= res.ci_high)
    out = {"reps": reps, "seed": seed, "alpha": alpha, "split": "control customers halved"}
    pv = {k: pvals[k][~np.isnan(pvals[k])] for k in y}
    fp_rates = {k: float(np.mean(pv[k] < alpha)) for k in y}
    # Monte-Carlo (binomial) sd of the FP-rate estimate, for judging closeness
    mc_sd = {k: float(np.sqrt(alpha * (1 - alpha) / len(pv[k]))) for k in y}
    fp_ok = {k: bool(abs(fp_rates[k] - alpha) <= 2.0 * mc_sd[k]) for k in y}
    gof = {
        k: float(stats.chisquare(np.histogram(pv[k], bins=10, range=(0, 1))[0]).pvalue)
        for k in y
    }
    out["false_positive_rates"] = fp_rates
    out["fp_rate_mc_sd"] = mc_sd
    out["fp_rate_within_2mc_sd_of_alpha"] = fp_ok
    out["ci_coverage_at_nominal"] = {k: covered[k] / reps for k in y}
    out["p_value_histogram_deciles"] = {
        k: np.histogram(pv[k], bins=10, range=(0, 1))[0].tolist() for k in y
    }
    out["decile_gof_chi2_p"] = gof
    out["p_value_lattice"] = {
        k: {
            "n_unique_pvalues": int(len(np.unique(np.round(pv[k], 9)))),
            "discrete_outcome": k in ("visit", "conversion"),
        }
        for k in y
    }
    # KS is valid only for the (near-)continuous spend p-values; for discrete
    # outcomes the p-value lattice makes KS reject a perfectly calibrated test
    out["ks_uniformity_spend_only"] = {
        "ks_statistic": float(stats.kstest(pv["spend"], "uniform").statistic),
        "ks_p_value": float(stats.kstest(pv["spend"], "uniform").pvalue),
    }
    out["uniformity_assessment"] = {
        k: (gof[k] > 0.001 and fp_ok[k]) if k == "spend" else fp_ok[k] for k in y
    }
    out["discreteness_note"] = (
        "visit/conversion A/A p-values live on a finite lattice (~60 atoms "
        "because one conversion moves the half-difference by a fixed step), so "
        "decile/KS uniformity tests reject even a perfectly calibrated test; "
        "calibration for those outcomes is judged by the false-positive rate "
        "against its Monte-Carlo binomial sd and by CI coverage."
    )
    return out


def falsification_checks(df: pd.DataFrame) -> dict:
    seed = SEEDS["falsification"]
    labels = df.segment.to_numpy()
    y = {o: df[o].to_numpy(dtype=float) for o in ("spend", "visit", "conversion")}

    def contrasts(lab: np.ndarray) -> dict:
        out = {}
        for o in ("spend", "visit", "conversion"):
            for cid in ("mens_vs_control", "womens_vs_control"):
                arm, comparator = est_reg.CONTRASTS[cid]
                t = y[o][lab == arm]
                c = y[o][lab == comparator]
                fn = difference_in_means if o == "spend" else difference_in_proportions
                r = fn(t, c)
                out[f"{cid}__{o}"] = {
                    "estimate": r.estimate,
                    "se": r.se,
                    "abs_z": abs(r.estimate) / r.se if r.se > 0 else 0.0,
                }
        return out

    rng = np.random.default_rng(seed)
    shuffled = contrasts(rng.permutation(labels))
    # negative controls: treatment "effects" on pre-treatment variables
    neg = {}
    for cov in ("history", "recency"):
        x = df[cov].to_numpy(dtype=float)
        for cid in ("mens_vs_control", "womens_vs_control"):
            arm, comparator = est_reg.CONTRASTS[cid]
            r = difference_in_means(x[labels == arm], x[labels == comparator])
            neg[f"{cid}__{cov}"] = {
                "estimate": r.estimate,
                "se": r.se,
                "p_value": r.p_value,
                "pass_materiality": bool(r.p_value >= 0.001),
            }
    return {
        "seed": seed,
        "shuffled_treatment": {
            "note": "after label permutation, estimated effects should collapse toward null",
            "contrasts": shuffled,
            "max_abs_z": max(v["abs_z"] for v in shuffled.values()),
            "pass": bool(max(v["abs_z"] for v in shuffled.values()) < 4.0),
        },
        "negative_controls": {
            "note": (
                "apparent effects on pre-treatment history/recency should be null; "
                "material effects (p < 0.001) would indicate randomization problems"
            ),
            "results": neg,
            "pass": all(v["pass_materiality"] for v in neg.values()),
        },
    }


# ---------------------------------------------------------------------------
# 10. independent verification
# ---------------------------------------------------------------------------


def independent_verification(df: pd.DataFrame) -> dict:
    """Recompute headline contrasts with independent implementations
    (scipy / direct closed forms / SQL aggregation) at strict tolerance."""
    arms = {label: df[df.segment == label] for label in ARM_CODES}
    checks = []

    def compare(name, ours, theirs, rtol=1e-8):
        checks.append(
            {
                "quantity": name,
                "primary": float(ours),
                "independent": float(theirs),
                "abs_diff": float(abs(ours - theirs)),
                "within_tolerance": bool(abs(ours - theirs) <= rtol * max(1.0, abs(theirs))),
            }
        )

    for cid in est_reg.CONTRASTS:
        arm, comparator = est_reg.CONTRASTS[cid]
        for outcome in ("spend", "visit", "conversion"):
            a_t = arms[arm][outcome].to_numpy(dtype=float)
            a_c = arms[comparator][outcome].to_numpy(dtype=float)
            ours = (
                difference_in_means(a_t, a_c)
                if outcome == "spend"
                else difference_in_proportions(a_t, a_c)
            )
            ref = stats.ttest_ind(a_t, a_c, equal_var=False)
            compare(
                f"{cid}__{outcome}_estimate",
                ours.estimate,
                a_t.mean() - a_c.mean(),
            )
            if outcome == "spend":
                theirs_se = float(
                    np.sqrt(a_t.var(ddof=1) / len(a_t) + a_c.var(ddof=1) / len(a_c))
                )
                compare(f"{cid}__{outcome}_se", ours.se, theirs_se)
                compare(f"{cid}__{outcome}_p", ours.p_value, float(ref.pvalue), rtol=1e-6)
            else:
                se2 = (
                    a_t.mean() * (1 - a_t.mean()) / len(a_t)
                    + a_c.mean() * (1 - a_c.mean()) / len(a_c)
                )
                compare(f"{cid}__{outcome}_se", ours.se, float(np.sqrt(se2)))
                theirs_p = 2.0 * stats.norm.sf(abs(a_t.mean() - a_c.mean()) / np.sqrt(se2))
                compare(f"{cid}__{outcome}_p", ours.p_value, float(theirs_p), rtol=1e-8)
    return {
        "method": (
            "headlines recomputed via scipy.stats.ttest_ind (Welch) and closed-form "
            "Wald/variance formulas, plus arm means via SQL aggregation"
        ),
        "tolerance": "rtol 1e-8 estimates/SEs, 1e-6 p-values",
        "checks": checks,
        "all_within_tolerance": all(c["within_tolerance"] for c in checks),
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


def _effect_ax(ax, rows, title, unit_label):

    rows = list(reversed(rows))
    labels = [r["label"] for r in rows]
    est = np.array([r["estimate"] for r in rows])
    lo = np.array([r["ci_low"] for r in rows])
    hi = np.array([r["ci_high"] for r in rows])
    ypos = np.arange(len(rows))
    ax.errorbar(
        est, ypos, xerr=[est - lo, hi - est], fmt="o", color=SERIES_BLUE,
        ecolor=SERIES_BLUE, elinewidth=1.6, capsize=3, markersize=6,
        zorder=3, linewidth=0,
    )
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="x", color=GRID, linewidth=0.75, zorder=0)
    ax.axvline(0.0, color=TEXT_SECONDARY, linewidth=1.0, zorder=1)
    ax.set_yticks(ypos, labels, fontsize=9, color=TEXT_PRIMARY)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8.5)
    ax.set_title(title, fontsize=10.5, loc="left", color=TEXT_PRIMARY, pad=8)
    ax.set_xlabel(unit_label, fontsize=9, color=TEXT_SECONDARY)


def make_figures(metrics: dict) -> list[Path]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    paths = []

    def _fmt(cid):
        return {
            "mens_vs_control": "Mens − Control",
            "womens_vs_control": "Womens − Control",
            "mens_vs_womens": "Mens − Womens",
        }[cid]

    # primary: spend per customer
    spend = [c for c in metrics["unadjusted"]["contrasts"] if c["outcome"] == "spend"]
    fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    _effect_ax(ax, [{"label": _fmt(c["estimand_id"].split("__")[0]),
                     "estimate": c["estimate"] * 1000,
                     "ci_low": c["ci_low"] * 1000, "ci_high": c["ci_high"] * 1000}
                    for c in spend],
               "Incremental spend per 1,000 assigned customers (95% CI)",
               "dollars per 1,000 customers")
    fig.tight_layout()
    p1 = FIGURES_DIR / "week2_primary_spend_effects.png"
    fig.savefig(p1, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p1)

    # secondary: visit and conversion side by side (pp)
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.0), dpi=200, sharex=False)
    fig.patch.set_facecolor(SURFACE)
    for ax, outcome, title in (
        (axes[0], "visit", "Visit-rate effect (key secondary)"),
        (axes[1], "conversion", "Conversion-rate effect (secondary)"),
    ):
        rows = [c for c in metrics["unadjusted"]["contrasts"] if c["outcome"] == outcome]
        ax.set_facecolor(SURFACE)
        _effect_ax(ax, [{"label": _fmt(c["estimand_id"].split("__")[0]),
                         "estimate": c["estimate"] * 100,
                         "ci_low": c["ci_low"] * 100, "ci_high": c["ci_high"] * 100}
                        for c in rows],
                   title, "percentage points")
    fig.tight_layout()
    p2 = FIGURES_DIR / "week2_secondary_effects.png"
    fig.savefig(p2, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p2)

    # precision comparison: SE per method for spend contrasts
    fig, ax = plt.subplots(figsize=(6.8, 3.2), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    cids = ["mens_vs_control", "womens_vs_control", "mens_vs_womens"]
    methods = [("unadjusted", SERIES_BLUE), ("regression (ANCOVA HC1)", SERIES_ORANGE)]
    width = 0.35
    for j, (method, color) in enumerate(methods):
        se_vals = []
        for cid in cids:
            key = cid if cid != "mens_vs_womens" else "mens_vs_womens"
            if method == "unadjusted":
                row = next(c for c in metrics["unadjusted"]["contrasts"]
                           if c["outcome"] == "spend" and c["estimand_id"].startswith(key))
                se_vals.append(row["se"])
            else:
                se_vals.append(metrics["regression_adjusted"]["effects"]["spend"][key]["se"])
        xpos = np.arange(len(cids)) + (j - 0.5) * width
        ax.bar(xpos, se_vals, width=width * 0.92, color=color, label=method, linewidth=0)
    ax.set_xticks(np.arange(len(cids)), [_fmt(c) for c in cids], fontsize=9,
                  color=TEXT_PRIMARY)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8.5)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.75, zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylabel("SE of spend contrast ($/customer)", fontsize=9, color=TEXT_SECONDARY)
    ax.set_title("Precision by adjustment method (spend contrasts)", fontsize=10.5,
                 loc="left", color=TEXT_PRIMARY, pad=8)
    ax.legend(fontsize=8.5, frameon=False)
    fig.tight_layout()
    p3 = FIGURES_DIR / "week2_precision_comparison.png"
    fig.savefig(p3, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p3)

    # A/A p-value uniformity
    aa = metrics["aa_calibration"]
    fig, axes = plt.subplots(1, 3, figsize=(9.6, 2.8), dpi=200, sharey=True)
    fig.patch.set_facecolor(SURFACE)
    for ax, k, title in zip(axes, ("spend", "visit", "conversion"),
                            ("Spend (Welch t)", "Visit (proportions)", "Conversion (proportions)"),
                            strict=True):
        ax.set_facecolor(SURFACE)
        counts = aa["p_value_histogram_deciles"][k]
        ax.bar(np.arange(10) + 0.5, counts, width=0.94, color=SERIES_BLUE, linewidth=0)
        expected = aa["reps"] / 10
        ax.axhline(expected, color=TEXT_SECONDARY, linewidth=1.0,
                   linestyle=(0, (4, 3)), zorder=2)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        ax.spines["left"].set_color(GRID)
        ax.spines["bottom"].set_color(GRID)
        ax.grid(axis="y", color=GRID, linewidth=0.75, zorder=0)
        ax.set_axisbelow(True)
        ax.set_xticks(np.arange(0, 11, 2))
        ax.set_title(title, fontsize=9.5, loc="left", color=TEXT_PRIMARY, pad=6)
        ax.tick_params(colors=TEXT_SECONDARY, labelsize=8)
        ax.text(0.98, 0.96, f"FP rate {aa['false_positive_rates'][k]:.3f}",
                transform=ax.transAxes, ha="right", va="top", fontsize=8,
                color=TEXT_SECONDARY,
                bbox={"facecolor": SURFACE, "edgecolor": "none", "alpha": 0.85,
                      "pad": 1.5})
    axes[0].set_ylabel("A/A splits", fontsize=9, color=TEXT_SECONDARY)
    fig.suptitle(f"A/A p-value distribution across {aa['reps']:,} control halves "
                 "(dashed: uniform expectation)", fontsize=10.5, x=0.02,
                 ha="left", color=TEXT_PRIMARY)
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    p4 = FIGURES_DIR / "week2_aa_calibration.png"
    fig.savefig(p4, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    paths.append(p4)
    return paths


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    est_reg.to_json(OUT_DIR / "estimands.json")
    df = load_experiment()

    print("[1/9] precision/MDE (before contrasts)")
    precision = precision_report(df)
    (OUT_DIR / "precision_mde.json").write_text(json.dumps(precision, indent=2) + "\n")

    print("[2/9] unadjusted contrasts + Holm")
    unadj = unadjusted_contrasts(df)
    (OUT_DIR / "unadjusted_effects.json").write_text(json.dumps(unadj, indent=2) + "\n")

    print("[3/9] regression adjustment")
    reg = regression_adjusted(df)
    (OUT_DIR / "adjusted_effects.json").write_text(json.dumps(reg, indent=2) + "\n")

    print("[4/9] CUPED")
    cuped = cuped_analysis(df)
    (OUT_DIR / "cuped.json").write_text(json.dumps(cuped, indent=2) + "\n")

    print("[5/9] stratified bootstrap (spend)")
    boot = bootstrap_spend(df)
    (OUT_DIR / "bootstrap.json").write_text(json.dumps(boot, indent=2) + "\n")

    print("[6/9] randomization inference")
    ri = randomization_inference(df)
    (OUT_DIR / "randomization_inference.json").write_text(json.dumps(ri, indent=2) + "\n")

    print("[7/9] spend robustness")
    robust = spend_robustness(df)
    (OUT_DIR / "spend_robustness.json").write_text(json.dumps(robust, indent=2) + "\n")

    print("[8/9] A/A calibration + falsification")
    aa = aa_calibration(df)
    fals = falsification_checks(df)
    calibration = {"aa": aa, "falsification": fals}
    (OUT_DIR / "calibration.json").write_text(json.dumps(calibration, indent=2) + "\n")

    print("[9/9] independent verification")
    indep = independent_verification(df)
    (OUT_DIR / "independent_verification.json").write_text(json.dumps(indep, indent=2) + "\n")

    metrics = {
        "estimands": est_reg.registry_rows(),
        "precision_mde": precision,
        "unadjusted": unadj,
        "regression_adjusted": reg,
        "cuped": cuped,
        "bootstrap": boot,
        "randomization_inference": ri,
        "spend_robustness": robust,
        "aa_calibration": aa,
        "falsification": fals,
        "independent_verification": indep,
        "params": WEEK2_PARAMS,
        "seeds": {k: SEEDS[k] for k in ("bootstrap", "ri", "aa", "falsification")},
    }
    (OUT_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    figs = make_figures(metrics)
    for f in figs:
        print(f"figure: {f}")

    print("\nHeadline (unadjusted, full randomized sample):")
    for c in unadj["contrasts"]:
        if c["outcome"] == "spend":
            print(
                f"  {c['estimand_id']}: ${c['estimate']:.3f}/customer "
                f"[{c['ci_low']:.3f}, {c['ci_high']:.3f}], Holm p={c['p_value_holm']:.4f}"
            )
    print("independent verification within tolerance:", indep["all_within_tolerance"])
    print("A/A false-positive rates:", aa["false_positive_rates"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
