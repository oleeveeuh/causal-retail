"""Prespecified heterogeneity analysis on development data (plan §14).

For each prespecified moderator (history, recency, channel, newbie, mens,
womens): a fully interacted treatment-by-moderator OLS on spend, an omnibus
joint Wald test of the interaction block, and descriptive segment-level
arm-vs-control effects with CIs. Holm across the six moderator omnibus tests.
No segment ranking by point estimate alone; adjustment covariates included.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .stats.multiplicity import holm

MODERATORS = ["history", "recency", "channel", "newbie", "mens", "womens"]


def _design_with_interactions(df: pd.DataFrame, moderator: str) -> pd.DataFrame:
    """Y ~ T_m + T_w + covariates + moderator + T_m*m + T_w*m (HC1 elsewhere)."""
    arm = df["arm_code"].to_numpy()
    d = pd.DataFrame(index=df.index)
    d["t_mens"] = (arm == 1).astype(float)
    d["t_womens"] = (arm == 2).astype(float)
    parts = [d]
    # base covariates (all prespecified moderators except the one interacted)
    for m in [b for b in MODERATORS if b != moderator]:
        parts.append(_encode_moderator(df, m, prefix=f"m_{m}_"))
    mod = _encode_moderator(df, moderator, center=True, prefix=f"mod_{moderator}_")
    parts.append(mod)
    d = pd.concat(parts, axis=1)
    for t in ("t_mens", "t_womens"):
        for col in mod.columns:
            d[f"{t}_x_{col}"] = d[t] * mod[col].to_numpy()
    return sm.add_constant(d, has_constant="add")


def _encode_moderator(df: pd.DataFrame, moderator: str, center: bool = False,
                      prefix: str | None = None) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    if moderator in ("history", "recency"):
        x = df[moderator].astype(float)
        if center:
            x = x - x.mean()
        out[f"{moderator}"] = x
    elif moderator in ("newbie", "mens", "womens"):
        x = df[moderator].astype(float)
        if center:
            x = x - x.mean()
        out[f"{moderator}"] = x
    else:  # channel: reference Phone
        out["channel_web"] = (df["channel"] == "Web").astype(float)
        out["channel_multichannel"] = (df["channel"] == "Multichannel").astype(float)
        if center:
            for c in list(out.columns):
                out[c] = out[c] - out[c].mean()
    if prefix:
        out = out.add_prefix(prefix)
    return out


def omnibus_interaction_test(df: pd.DataFrame, outcome: str = "spend") -> dict:
    """Per-moderator joint Wald tests + Holm across moderators."""
    y = df[outcome].to_numpy(dtype=float)
    results = {}
    pvals = {}
    for moderator in MODERATORS:
        X = _design_with_interactions(df, moderator)
        fit = sm.OLS(y, X).fit(cov_type="HC1")
        inter_cols = [c for c in X.columns if "_x_" in c]
        names = list(X.columns)
        w = np.zeros((len(inter_cols), len(names)))
        for i, c in enumerate(inter_cols):
            w[i, names.index(c)] = 1.0
        test = fit.wald_test(w, scalar=True)
        pvals[moderator] = float(np.ravel(np.asarray(test.pvalue))[0])
        results[moderator] = {
            "n_interaction_terms": len(inter_cols),
            "wald_chi2": float(np.ravel(np.asarray(test.statistic))[0]),
            "p_value": pvals[moderator],
        }
    adjusted = holm(list(pvals.values()))
    for mod, adj in zip(pvals, adjusted, strict=True):
        results[mod]["p_value_holm_across_moderators"] = adj
    return {
        "outcome": outcome,
        "moderators": MODERATORS,
        "tests": results,
        "any_holm_significant_at_005": bool(min(adjusted) <= 0.05),
    }


def segment_effects(df: pd.DataFrame, outcome: str = "spend") -> dict:
    """Descriptive arm-vs-control effects within prespecified segments (CIs).

    Segments (prespecified): history terciles (dev-based boundaries), recency
    <=/> 6 months, channel (3), newbie (2), mens-only shoppers, womens-only
    shoppers, both-category shoppers. All segments reported; none selected.
    """
    from .stats.estimators import difference_in_means

    y = df[outcome].to_numpy(dtype=float)
    arm = df["arm_code"].to_numpy()
    hist = df["history"].to_numpy(dtype=float)
    ter = np.quantile(hist, [1 / 3, 2 / 3])
    seg_defs: dict[str, np.ndarray] = {
        "history_low": hist <= ter[0],
        "history_mid": (hist > ter[0]) & (hist <= ter[1]),
        "history_high": hist > ter[1],
        "recency_le_6": df["recency"].to_numpy() <= 6,
        "recency_gt_6": df["recency"].to_numpy() > 6,
        "channel_web": (df["channel"] == "Web").to_numpy(),
        "channel_phone": (df["channel"] == "Phone").to_numpy(),
        "channel_multichannel": (df["channel"] == "Multichannel").to_numpy(),
        "newbie": df["newbie"].to_numpy() == 1,
        "established": df["newbie"].to_numpy() == 0,
        "mens_only": ((df["mens"] == 1) & (df["womens"] == 0)).to_numpy(),
        "womens_only": ((df["mens"] == 0) & (df["womens"] == 1)).to_numpy(),
        "both_categories": ((df["mens"] == 1) & (df["womens"] == 1)).to_numpy(),
    }
    out: dict[str, dict] = {}
    for seg, mask in seg_defs.items():
        if mask.sum() < 100:
            continue
        out[seg] = {"n": int(mask.sum())}
        for code, label in ((1, "mens_vs_control"), (2, "womens_vs_control")):
            res = difference_in_means(y[mask & (arm == code)], y[mask & (arm == 0)])
            out[seg][label] = {
                "estimate": res.estimate,
                "se": res.se,
                "ci_low": res.ci_low,
                "ci_high": res.ci_high,
                "p_value": res.p_value,
            }
    return {"outcome": outcome, "segments": out}


def heterogeneity_summary(df: pd.DataFrame) -> dict:
    """Omnibus + segment tables for spend and visit (the decision outcomes)."""
    omnibus_spend = omnibus_interaction_test(df, "spend")
    omnibus_visit = omnibus_interaction_test(df, "visit")
    return {
        "note": (
            "Development data only. Omnibus tests are Holm-adjusted across the "
            "six prespecified moderators; segment estimates are descriptive "
            "with CIs and are not ranked for selection."
        ),
        "spend": {"omnibus": omnibus_spend, "segments": segment_effects(df, "spend")},
        "visit": {"omnibus": omnibus_visit, "segments": segment_effects(df, "visit")},
    }
