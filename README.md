# Hillstrom Three-Arm Randomized Email Experiment

**Abstract.** I analyse the Hillstrom three-arm randomized email experiment
(64,000 customers) under a predeclared analysis plan. Confirmatory ITT
effects are estimated per arm; an uplift model is evaluated and refused for
deployment because its targeting gains do not survive audit. Most of the work is the decision procedure: estimation, uncertainty, and documenting why deployment was refused.

## Contents

- [Repository map](#repository-map)
- [Outcome hierarchy (per ANALYSIS_PLAN.md §5)](#outcome-hierarchy-per-analysis_planmd-5)
- [Reproduction](#reproduction)
- [Current status](#current-status)
- [Independence statement](#independence-statement)


A reproducible, plan-governed causal analysis of the MineThatData / IBM
"Email Analytics" experiment (64,000 customers randomized to **Men's Email**,
**Women's Email**, or **No Email**), answering one business question:

> Does sending either email produce enough incremental spend to justify
> a campaign launch -- and can personalized targeting beat the best
> uniform campaign?

Status: **complete (Weeks 1–3).** Design validated; confirmatory contrasts
estimated under the frozen plan; two frozen uplift learners evaluated on a
single-use held-out split and **deployment refused** (AMENDMENTS #3 documents
a post-audit protocol caveat: the gate selected the better of two learners on
held-out results -- the refusal is robust because both learners fail
independently); final recommendation: **uniform Men's Email campaign** (see
`reports/final_decision_memo.md`). No published solutions were consulted at any
point in this work.

## Repository map

| Path | Contents |
|---|---|
| `ANALYSIS_PLAN.md` | Binding pre-analysis plan (§1–§25) |
| `AMENDMENTS.md` | Amendment log: original vs revised spec, reason, confirmatory/exploratory status |
| `PLAN_COVERAGE.md` | Plan section → code / test / artifact / status traceability |
| `src/hillstrom/` | Python package: config, acquisition, data dictionary, DuckDB layer, stats utilities, diagnostics |
| `sql/` | Immutable raw layer, typed clean layer, frozen split manifest, experiment views, SQL quality gate |
| `tests/` | pytest suite: statistical correctness on synthetic data + repo contract tests |
| `data/README.md` | Provenance record and data dictionary (field-level pre-treatment / treatment / post-treatment roles) |
| `data/raw/` | Checksum-pinned source file (**not** committed to Git) |
| `data/processed/` | Regenerated DuckDB database (not committed) |
| `results/` | Machine-readable artifacts and figures |
| `reports/` | Written reports (design validation, confirmatory analysis, decision memo) |
| `dashboard/` | Tableau workbook skeleton (`hillstrom_email_decision.twb`, authored from the extract contract; **rendering not validated** -- no Tableau in the build environment) |

## Outcome hierarchy (per ANALYSIS_PLAN.md §5)

1. **Primary:** `spend` per assigned customer (mean dollars, two-week window,
   all assigned customers including zeros)
2. **Key secondary:** `visit` site-return rate (not "retention" -- that term is
   reserved for unobserved long-run behavior)
3. **Secondary:** `conversion` repeat-purchase rate
4. Descriptive mechanism metrics condition on post-treatment behavior and never
   replace intention-to-treat outcomes

`visit`, `conversion`, and `spend` are **post-treatment** and are prohibited as
targeting features, adjustment covariates, and balance diagnostics.

## Reproduction

```bash
make setup         # venv + pinned dependencies (requirements-lock.txt)
make acquire       # checksum-verified download (manual fallback in data/README.md)
make db            # DuckDB layers + SQL quality gate (fails loudly on violations)
make diagnostics   # randomization diagnostics: SRM, SMD balance, omnibus, propensity falsification
make week2         # confirmatory analysis: MDE, contrasts, adjustment, bootstrap, RI, A/A
make week3         # heterogeneity, policies, single-use evaluation, gate, cost sensitivity (~10-15 min)
make extracts      # contract-checked Tableau extracts + checksum manifest
make test          # full test suite
make lint          # ruff
make typecheck     # mypy
make week1         # db + diagnostics + test + lint + typecheck
```

Environment: Python 3.11; all fixed seeds live in `src/hillstrom/config.py`
(`SEEDS`); the development/evaluation split is frozen in
`sql/030_split.sql` + the `policy_split_manifest` table.

## Current status

- **Week 1:** repository foundation, data provenance and dictionary, SQL data
  layer with contract checks, frozen 60/40 treatment-stratified policy split,
  randomization diagnostics (all clean), unit-tested statistical utilities.
- **Week 2:** confirmatory analysis. Both emails increase two-week spend per
  assigned customer -- Men's Email +$0.77/customer (95% CI +$0.49…+$1.05, Holm
  p < 0.0001), Women's Email +$0.42 (Holm p = 0.002); Men's over Women's +$0.35
  (Holm p = 0.031). Calibration (2,000 A/A splits), falsification, negative
  controls, bootstrap, and randomization inference all pass; independent
  recomputation agrees to machine precision.
- **Week 3:** heterogeneity (none detectable for spend), T-/X-learner policies
  under a 10k-recipient capacity, single-use doubly-robust off-policy evaluation,
  stability analysis, and the personalization gate -- which
  **failed** (T-learner −$0.018 and X-learner +$0.002 vs the comparison policy --
  Men's Email sent to the CATE-ranked top 10,000, itself a targeted
  recipient-selection policy; both CIs spanning zero; miscalibrated uplift
  scores; cost criteria unmet), so
  deployment is refused and the uniform **Men's Email** campaign is recommended
  (AMENDMENTS #3 documents gate protocol caveats found in post-audit review).
  Cost sensitivity: break-even
  cost ≈ $0.29/email at a 30% margin; no-email preferred in 17/48 scenarios,
  always with contact cost ≥ $0.25 (12 at $0.50 across all margins tested,
  5 at $0.25 with margins ≤ 0.30). Final deliverables: technical report, one-page
  decision memo, 7 contract-checked Tableau extracts with checksums, Tableau
  workbook skeleton, portfolio summary.

## Independence statement

No published solutions, notebooks, or reported treatment effects for this
dataset were consulted at any point. The raw CSV was retrieved from public
mirrors and verified byte-identical across three independent copies before
pinning its SHA-256; only the data file was used, never third-party analysis.
