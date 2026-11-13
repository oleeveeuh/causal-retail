"""Randomization diagnostics (ANALYSIS_PLAN.md §9) — design validation only.

Runs on the full randomized sample BEFORE any treatment-effect estimation:

- sample-ratio-mismatch test on arm counts
- standardized mean differences for all pre-treatment covariates vs control
- omnibus balance test (multinomial logistic likelihood-ratio test)
- treatment-prediction falsification (cross-validated propensity model)

None of these use post-treatment outcomes, and none output any treatment
contrast. Covariate adjustment remains prespecified regardless of individual
balance results (§9), so no variable selection happens here.

Usage: ``python -m hillstrom.diagnostics`` (or ``make diagnostics``).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from .config import (
    ARM_CODES,
    ARM_LABELS,
    CONTROL_LABEL,
    DB_PATH,
    EXPERIMENT_VIEW,
    FIGURES_DIR,
    RESULTS_DIR,
    SEEDS,
)
from .dictionary import encode_covariates
from .stats.smd import standardized_mean_difference

BALANCE_THRESHOLD = 0.1  # conventional |SMD| concern threshold


# ---------------------------------------------------------------------------
# Diagnostics primitives (pure, unit-tested on synthetic data)
# ---------------------------------------------------------------------------


def sample_ratio_mismatch(
    counts: dict[str, int], expected: dict[str, float]
) -> dict:
    """Chi-square goodness-of-fit test of observed arm counts vs expected
    proportions. Large chi-square (small p) indicates a randomization failure
    (sample ratio mismatch), not a treatment effect."""
    labels = list(counts)
    observed = np.array([counts[a] for a in labels], dtype=float)
    probs = np.array([expected[a] for a in labels], dtype=float)
    probs = probs / probs.sum()
    chi2, p = stats.chisquare(observed, probs * observed.sum())
    return {
        "observed": {a: int(counts[a]) for a in labels},
        "expected_proportions": {a: float(probs[i]) for i, a in enumerate(labels)},
        "chi2": float(chi2),
        "df": len(labels) - 1,
        "p_value": float(p),
        "pass": bool(p >= 0.001),
    }


def omnibus_balance(features: pd.DataFrame, arm_code: np.ndarray) -> dict:
    """Omnibus balance: multinomial logistic regression of arm assignment on all
    pre-treatment covariates; likelihood-ratio test against the intercept-only
    model. A small p suggests covariates jointly predict assignment."""
    X = features.to_numpy(dtype=float)
    y = np.asarray(arm_code)
    full = LogisticRegression(solver="lbfgs", C=np.inf, max_iter=5000)
    full.fit(X, y)
    null = LogisticRegression(solver="lbfgs", C=np.inf, max_iter=5000)
    null.fit(np.zeros((y.size, 1)), y)
    ll_full = -log_loss(y, full.predict_proba(X), normalize=False)
    ll_null = -log_loss(y, null.predict_proba(np.zeros((y.size, 1))), normalize=False)
    k = X.shape[1]
    n_classes = np.unique(y).size
    lrt = 2.0 * (ll_full - ll_null)
    df = k * (n_classes - 1)
    return {
        "loglik_full": float(ll_full),
        "loglik_null": float(ll_null),
        "lrt_chi2": float(lrt),
        "df": int(df),
        "p_value": float(stats.chi2.sf(lrt, df)),
        "n_features": int(k),
        "n_classes": int(n_classes),
    }


def propensity_falsification(
    features: pd.DataFrame,
    arm_code: np.ndarray,
    seed: int,
    n_folds: int = 5,
) -> dict:
    """Cross-validated treatment-prediction falsification: if assignment is
    random, pre-treatment covariates cannot predict the arm (AUC ~ 0.5 per
    one-vs-rest class, accuracy ~ chance)."""
    X = features.to_numpy(dtype=float)
    y = np.asarray(arm_code)
    clf = LogisticRegression(solver="lbfgs", C=np.inf, max_iter=5000)
    cv = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    proba = cross_val_predict(clf, X, y, cv=cv, method="predict_proba")
    classes = np.unique(y)  # predict_proba columns follow sorted class order
    aucs = {
        ARM_LABELS.get(int(c), str(c)): float(
            roc_auc_score((y == c).astype(int), proba[:, i])
        )
        for i, c in enumerate(classes)
    }
    return {
        "cv_folds": n_folds,
        "per_class_auc_ovr": aucs,
        "macro_auc_ovr": float(np.mean(list(aucs.values()))),
        "accuracy": float(accuracy_score(y, classes[np.argmax(proba, axis=1)])),
        "chance_accuracy": float(1.0 / len(classes)),
    }


# ---------------------------------------------------------------------------
# Figure (static matplotlib, light surface; palette slots 1-2, fixed order)
# ---------------------------------------------------------------------------

SERIES_COLORS = {1: "#2a78d6", 2: "#eb6834"}  # categorical slots 1-2 (light mode)
TEXT_PRIMARY = "#1a1a19"
TEXT_SECONDARY = "#5f5e58"
GRID = "#e6e5e0"
SURFACE = "#ffffff"


def plot_balance(smd: pd.DataFrame, out_path: Path) -> Path:
    """SMD dot plot: one row per covariate, one dot per arm vs control, with
    the +/-0.1 concern band annotated. Two series -> legend present."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    covs = smd["covariate"].drop_duplicates().tolist()[::-1]
    fig, ax = plt.subplots(figsize=(7.0, 4.6), dpi=200)
    fig.patch.set_facecolor(SURFACE)
    ax.set_facecolor(SURFACE)
    y_positions = np.arange(len(covs))
    offset = 0.16
    for arm_code in (1, 2):
        label = ARM_LABELS[arm_code]
        vals = [
            float(smd.loc[(smd.covariate == c) & (smd.arm == label), "smd"].iloc[0])
            for c in covs
        ]
        ax.scatter(
            vals,
            y_positions + (offset if arm_code == 1 else -offset),
            s=36,
            color=SERIES_COLORS[arm_code],
            label=label,
            zorder=3,
            linewidth=0,
        )
    for i, bound in enumerate((-BALANCE_THRESHOLD, BALANCE_THRESHOLD)):
        ax.axvline(
            bound,
            color=TEXT_SECONDARY,
            linewidth=1.0,
            linestyle=(0, (4, 3)),
            zorder=1,
            label="|SMD| = 0.1 concern threshold" if i == 1 else None,
        )
    ax.axvline(0.0, color=GRID, linewidth=1.0, zorder=1)
    ax.set_yticks(y_positions, covs, color=TEXT_PRIMARY, fontsize=9)
    ax.set_xlim(-0.32, 0.32)
    ax.set_xlabel(
        f"Standardized mean difference vs control ({CONTROL_LABEL})",
        color=TEXT_SECONDARY, fontsize=9,
    )
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=8.5)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="x", color=GRID, linewidth=0.75, zorder=0)
    ax.legend(loc="lower right", fontsize=8.5, frameon=False, title=None)
    ax.set_title(
        "Pre-treatment covariate balance across arms (design validation)",
        color=TEXT_PRIMARY, fontsize=10.5, loc="left", pad=10,
    )
    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight", facecolor=SURFACE)
    plt.close(fig)
    return out_path


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def run(db_path: Path = DB_PATH, seed: int | None = None) -> dict:
    seed = SEEDS["diagnostics"] if seed is None else seed
    conn = duckdb.connect(str(db_path), read_only=True)
    try:
        df = conn.execute(
            f"SELECT customer_id, segment, arm_code, {', '.join(_COVARIATE_SOURCES)} "
            f"FROM {EXPERIMENT_VIEW}"
        ).df()
    finally:
        conn.close()

    counts = {label: int((df["segment"] == label).sum()) for label in ARM_CODES}
    srm = sample_ratio_mismatch(counts, {a: 1 / 3 for a in ARM_CODES})

    features = encode_covariates(df)
    arm_code = df["arm_code"].to_numpy()
    smd = _smd_table(df, features)
    omnibus = omnibus_balance(features, arm_code)
    prop = propensity_falsification(features, arm_code, seed)

    out: dict = {
        "n_customers": int(len(df)),
        "sample_ratio_mismatch": srm,
        "smd": smd.to_dict(orient="records"),
        "smd_max_abs_per_arm": {
            arm: float(g["smd"].abs().max())
            for arm, g in smd.groupby("arm")
        },
        "omnibus_balance": omnibus,
        "propensity_falsification": prop,
        "balance_threshold": BALANCE_THRESHOLD,
        "interpretation": {
            "srm_pass": srm["pass"],
            "all_smd_below_threshold": bool(smd["smd"].abs().max() < BALANCE_THRESHOLD),
            "omnibus_pass": bool(omnibus["p_value"] >= 0.05),
            "falsification_pass": bool(
                prop["macro_auc_ovr"] < 0.55
                and prop["accuracy"] < 1.5 * prop["chance_accuracy"]
            ),
        },
        "note": (
            "Design validation only. No treatment contrasts estimated. "
            "Balance results do not select adjustment variables; adjustment "
            "remains prespecified per ANALYSIS_PLAN.md sections 9 and 11."
        ),
    }

    out_dir = RESULTS_DIR / "week1"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "randomization_diagnostics.json").write_text(json.dumps(out, indent=2) + "\n")
    smd.to_csv(out_dir / "balance_smd.csv", index=False)
    fig_path = plot_balance(smd, FIGURES_DIR / "week1_balance_smd.png")

    print(f"SRM: chi2={srm['chi2']:.3f} df={srm['df']} p={srm['p_value']:.3f}")
    print(f"max |SMD| per arm: {out['smd_max_abs_per_arm']}")
    print(f"omnibus LRT: chi2={omnibus['lrt_chi2']:.2f} df={omnibus['df']} "
          f"p={omnibus['p_value']:.3f}")
    print(f"propensity CV: macro AUC={prop['macro_auc_ovr']:.3f} "
          f"accuracy={prop['accuracy']:.3f} (chance {prop['chance_accuracy']:.3f})")
    print(f"figure: {fig_path}")
    return out


#: covariate columns sourced from the experiment view (pre-treatment only)
_COVARIATE_SOURCES = [
    "recency", "history", "mens", "womens", "newbie", "channel", "zip_code"
]


def _smd_table(df: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    """SMD per covariate (expanded encodings) per arm vs control."""
    control_mask = df["segment"] == CONTROL_LABEL
    rows = []
    for cov in features.columns:
        x_c = features.loc[control_mask, cov].to_numpy(dtype=float)
        for code in (1, 2):
            mask = df["arm_code"].to_numpy() == code
            rows.append(
                {
                    "covariate": cov,
                    "arm": ARM_LABELS[code],
                    "n_treatment": int(mask.sum()),
                    "n_control": int(control_mask.sum()),
                    "smd": standardized_mean_difference(
                        features.loc[mask, cov].to_numpy(dtype=float), x_c
                    ),
                }
            )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    run()
    sys.exit(0)
