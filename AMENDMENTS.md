# Amendment Log

Per `ANALYSIS_PLAN.md` §1 (governance): any deviation from the pre-analysis plan must be
recorded here with the original specification, revised specification, reason, whether
treatment contrasts had already been viewed, and the resulting analysis status
(confirmatory vs exploratory).

| # | Date | Plan section | Original spec | Revised spec | Reason | Contrasts already viewed? | Status |
|---|------|--------------|---------------|--------------|--------|---------------------------|--------|
| 1 | 2026-11-13 | §13 (spend robustness) | Winsorized spend as secondary robustness check (percentile unspecified in plan) | Winsorize pooled spend at P99.5 and P99.9 | The natural first choice (P95/P99 of pooled spend) is degenerate at $0 because ~99.1% of customers spend nothing; caps must sit inside the spending tail to bind | **Yes** — spend contrasts had been viewed when the degeneracy was discovered | Exploratory (secondary robustness only; primary estimand and confirmatory contrasts unchanged) |
| 2 | 2026-11-13 | §10 (MDE thresholds) | MDEs to be "compared with effects considered practically meaningful" (thresholds unspecified in plan) | Declared practical thresholds: $1.00 spend/customer; 1.0pp visit; 0.5pp conversion | Plan required a comparison but named no thresholds; declared in `hillstrom.config.WEEK2_PARAMS` and rendered in the precision report **before** treatment contrasts were viewed | No | Confirmatory (thresholds are context for interpretation, not a selection rule) |

No other amendments. The primary estimand (mean spend per assigned customer), outcome
hierarchy, multiplicity families, and decision framework are unchanged.
