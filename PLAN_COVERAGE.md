# Plan Coverage Matrix

Traceability from `ANALYSIS_PLAN.md` (and the Week 1 requirements) to code,
tests, and artifacts. Status legend: **done** · **partial** · **planned** (later
week, explicitly not started).

## Week 1 — repository foundation, provenance, SQL, split, design diagnostics

| Requirement | Code | Tests | Artifacts | Status |
|---|---|---|---|---|
| Repository structure (README, plan, amendments, pyproject, lock, .gitignore, data/src/sql/tests/results/reports/dashboard, Makefile) | repo root | — | `README.md`, `AMENDMENTS.md`, `pyproject.toml`, `requirements-lock.txt`, `Makefile`, `dashboard/README.md` placeholder | done |
| Deterministic acquisition + documented manual fallback | `src/hillstrom/acquire.py`, `make acquire` | `tests/test_acquire.py` (checksum pass/fail, mirror fallback, idempotent reuse, no repo pollution) | `data/README.md`, `results/week1/provenance.json` | done |
| Provenance: source, retrieval date, size, SHA-256, redistribution, expected schema, expected row count | `config.DATASET`, `acquire.verify_file`, SQL check 001 | `tests/test_acquire.py`, `tests/test_integration_real_data.py` | `data/README.md` (provenance table), `results/week1/provenance.json` | done |
| Data dictionary classifying every field; visit/conversion/spend marked post-treatment and banned as targeting features | `src/hillstrom/dictionary.py`, `config.POLICY_FEATURES` | `tests/test_config_dictionary.py::test_outcomes_*` | `data/README.md` (dictionary table) | done |
| Immutable raw table | `sql/001_raw.sql`, `db._load_raw` (insert-once + SHA guard) | `tests/test_quality_gate_loud.py`, `tests/test_split_db.py` | DuckDB `raw_hillstrom` | done |
| Typed clean table | `sql/010_clean.sql` (documented label-comma normalization) | `tests/test_split_db.py`, integration tests | DuckDB `clean_customers` | done |
| Experiment-analysis view | `sql/040_views.sql` | `tests/test_split_db.py::test_experiment_view_joins_clean_and_manifest` | DuckDB `v_experiment_analysis` | done |
| Customer-level policy-split manifest (immutable) | `sql/030_split.sql`, `db._manifest_ok` rebuild guard | `tests/test_split_db.py` (reproducibility, seed dependence, outcome independence, force-rebuild) | DuckDB `policy_split_manifest`, `results/week1/split_summary.json` | done |
| Data-quality results table + loud failure | `sql/050_quality_checks.sql` (24 checks), `db.run_quality_gate` → `DataQualityError` | `tests/test_quality_gate_loud.py` (7 corrupted variants, each raising with the right check id) | `results/week1/quality_checks.{json,csv}` | done |
| SQL checks: row count, duplicates, missingness, treatment labels, binary outcome domains, nonnegative spend, valid covariate ranges, arm counts, cross-field inconsistencies | `sql/050_quality_checks.sql` checks 001–024 | same as above | same as above | done |
| Deterministic 60/40 split, stratified by arm, fixed seed in config, no outcome stratification | `sql/030_split.sql`, `config.SEEDS['split']`, `config.SPLIT_DEVELOPMENT_FRACTION` | `tests/test_split_db.py` (stratification exactness, outcome independence) | `results/week1/split_summary.json`: dev 38,399 / eval 25,601 | done |
| Split tests: no overlap, complete coverage, treatment proportions | `sql/050` checks 021–023 | `tests/test_split_db.py::test_split_no_overlap_and_complete_coverage`, `::test_split_stratified_by_arm` | quality gate output | done |
| Sample-ratio-mismatch test | `diagnostics.sample_ratio_mismatch` | `tests/test_diagnostics.py::test_srm_*` | `results/week1/randomization_diagnostics.json` | done |
| SMDs for all pre-treatment covariates | `stats/smd.py`, `diagnostics._smd_table` | `tests/test_smd_ci.py::test_smd_*` | `results/week1/balance_smd.csv`, figure | done |
| Omnibus balance diagnostic | `diagnostics.omnibus_balance` (multinomial logistic LRT) | `tests/test_diagnostics.py::test_omnibus_*` | same JSON | done |
| Treatment-prediction falsification on pre-treatment covariates only | `diagnostics.propensity_falsification` (5-fold CV) | `tests/test_diagnostics.py::test_propensity_*` | same JSON | done |
| No isolated balance p-values used to select adjustment variables | `diagnostics.run` note + fixed covariate set from plan §11 | `tests/test_config_dictionary.py` (fixed feature set) | interpretation flags, no selection logic | done |
| Machine-readable diagnostics output + one concise figure | `diagnostics.run`, `diagnostics.plot_balance` | `tests/test_diagnostics.py::test_run_end_to_end_*` (incl. no-contrast-keys assertion) | `randomization_diagnostics.json`, `results/figures/week1_balance_smd.png` | done |
| Difference-in-means estimator | `stats/estimators.difference_in_means` | `tests/test_estimators.py` (matches `scipy.ttest_ind` Welch) | — | done |
| Difference-in-proportions estimator | `stats/estimators.difference_in_proportions` (Wald SE) | `tests/test_estimators.py` | — | done |
| Holm correction | `stats/multiplicity.holm`, `holm_rejections` | `tests/test_multiplicity.py` (textbook example, monotonicity, FWER simulation) | — | done |
| MDE/power functions | `stats/power.py` | `tests/test_power_mde.py` (closed forms, monotonicity, MDE→power roundtrip) | — | done |
| Stratified bootstrap index generator | `stats/resampling.bootstrap_indices_by_arm` | `tests/test_resampling.py` (arm preservation, determinism) | — | done |
| Three-arm permutation generator | `stats/resampling.permutation_arm_labels` | `tests/test_resampling.py` (exact arm counts) | — | done |
| Standardized mean difference | `stats/smd.py` | `tests/test_smd_ci.py` | — | done |
| Robust CI helpers | `stats/ci.py` (Welch t, Wilson, percentile, normal) | `tests/test_smd_ci.py` | — | done |
| Full test suite + lint + typecheck | `Makefile` targets | `make test lint typecheck` — 82 passed; ruff clean; mypy clean | — | done |
| README: business question, dataset/design, outcome hierarchy, repo map, reproduction, status, independence statement | `README.md` | — | — | done |
| PLAN_COVERAGE for Week 1 | this file | — | — | done |

## Week 2 — confirmatory experiment analysis

| Requirement | Code | Tests | Artifacts | Status |
|---|---|---|---|---|
| Machine-readable estimand registry (9 estimands, roles, estimators, families, units) | `src/hillstrom/estimands.py` | `tests/test_estimands.py` (exactly-once, roles, family sizes) | `results/week2/estimands.json`, metrics.json `estimands` | done |
| MDE + precision report before contrasts; native + per-1,000 units; vs practical thresholds; no retrospective power | `week2.precision_report`, `config.WEEK2_PARAMS` (thresholds declared pre-contrast, AMENDMENTS #2) | `tests/test_week2_pipeline.py::test_precision_report_uses_control_moments_only` | `results/week2/precision_mde.json`, report §1 | done |
| Unadjusted effects for all 9 contrasts (means/rates, SEs, CIs, Holm within separate families, per-1,000) | `week2.unadjusted_contrasts` | `test_unadjusted_recovers_known_spend_effects`, `test_holm_applied_within_families_only` | `unadjusted_effects.json`, report §3 | done |
| Fully interacted regression adjustment, centered covariates, HC1; synthetic validation; side-by-side | `stats/regression.py`, `week2.regression_adjusted` | `tests/test_regression_cuped.py` (recovery of known ATEs, agreement with unadjusted on RCT, coding checks) | `adjusted_effects.json`, report §4 | done |
| CUPED with historical spend (corr, θ, variance reduction, SE change, before/after); promotion rule | `stats/cuped.py`, `week2.cuped_analysis` | `tests/test_regression_cuped.py::test_cuped_*` | `cuped.json`, report §5 | done (not promoted — ρ ≈ 0) |
| Stratified bootstrap, predeclared reps/seed/method/failure handling; vs analytical | `week2.bootstrap_spend`, `stats/resampling` | `test_bootstrap_covers_true_effect` | `bootstrap.json`, report §6 | done |
| Randomization inference preserving arm counts; sharp-null p-values vs asymptotic | `week2.randomization_inference` | `test_randomization_inference_null_vs_effect` | `randomization_inference.json`, report §7 | done |
| Spend robustness: raw-dollar primary, two-part decomposition (labeled descriptive), winsorized [E], log1p [E] | `week2.spend_robustness` | `test_spend_robustness_decomposition_identity`, `test_decomposition_handles_purchaserless_arms`, `test_winsorized_direction_preserved` | `spend_robustness.json`, report §8; winsorization amendment in AMENDMENTS #1 | done |
| A/A ≥ 1,000 splits: FP rate, p-value distribution, CI coverage | `week2.aa_calibration` (2,000 reps) | `test_aa_calibration_and_falsification_on_synthetic_null` | `calibration.json`, report §9, figure | done |
| Shuffled-treatment falsification + negative controls (history, recency) | `week2.falsification_checks` | same | `calibration.json`, report §9 | done |
| Confirmatory report, metrics.json, primary + secondary + precision + calibration figures, draft decision memo (uniform only) | `week2.main`, `week2.make_figures` | end-to-end determinism (metrics.json bit-identical across runs) | `reports/week2_confirmatory_analysis.md`, `reports/week2_decision_memo.md`, `results/week2/metrics.json`, 4 figures | done |
| Synthetic known-effect tests for estimators, adjustment, CUPED, bootstrap, RI, Holm, negative controls | test files above + `tests/test_estimators.py`, `tests/test_multiplicity.py` | 104 tests green | — | done |
| Independent recomputation at strict tolerance | `week2.independent_verification` (scipy Welch + closed forms) | `test_independent_verification_passes_and_matches_truth` | `independent_verification.json` (27/27 within tolerance, max diff 2.6e-18) | done |
| Traceability + confirmatory/exploratory labels | PLAN_COVERAGE, report §status markers, AMENDMENTS | — | — | done |
| Boundaries: no uplift learners, no evaluation-set inspection, primary outcome unchanged, no post-hoc models | evaluation split untouched (code never reads `split == 'evaluation'` in week2) | split tests + full-suite green | — | done |

## Week 3 — heterogeneity, policy learning, business decision, final audit

| Requirement | Code | Tests | Artifacts | Status |
|---|---|---|---|---|
| Prespecified heterogeneity: interaction models, omnibus tests, segment effects, multiplicity control, uncertainty over rankings | `src/hillstrom/heterogeneity.py` (6 moderators, HC1, Holm across moderators) | smoke-tested on synthetic + full-suite; `tests/test_diagnostics.py` covers primitives | `results/week3/heterogeneity.json`, report §5 | done (no spend heterogeneity; visit heterogeneity real) |
| Cross-fitting infrastructure: fixed arm-stratified folds, identical across models, OOF nuisances, no leakage, deterministic, coverage/overlap tests | `src/hillstrom/crossfit.py` | `tests/test_crossfit.py` (determinism, per-arm balance, index-based OOF no-leakage contract) | fold coverage in `evaluation.json` | done |
| Candidate models: T-learner, X-learner (causal forest optional — skipped, documented) | `src/hillstrom/learners.py` (fixed GBM budget, no search) | `tests/test_learners.py` (heterogeneous-effect recovery, dispatch) | freeze manifest `causal_forest.reason` | done |
| Executable policies 1–7 under capacity (top 15.625%, rest no email), frozen before evaluation | `src/hillstrom/policies.py` | `tests/test_policies.py` (exact capacity, negative-uplift exclusion, business-rule conditions, determinism) | `results/week3/freeze_manifest.json` (code hashes, seeds, hyperparams) | done |
| Held-out OPE: IPW + DR/AIPW, known propensities, stratified bootstrap | `src/hillstrom/ope.py`, `week3.evaluate_policies` | `tests/test_ope.py` (unbiasedness on synthetic RCT, ESS, allocation) | `results/week3/evaluation.json`, report §6 | done |
| Reports: value/customer, incremental per 1,000, conversions per 1,000, CIs, ESS, allocation, capacity utilization; vs best uniform (not only no-email) | same | same | policy comparison figure, `policy_comparison.csv` extract | done |
| Uplift diagnostics: Qini, AUUC, uplift-at-k, calibration by band, monotonicity, tail stability; secondary only | `src/hillstrom/uplift_diag.py` | `tests/test_uplift_diag.py` (curve endpoints, Qini signal/noise, calibration monotonicity) | `evaluation.json.uplift_diagnostics`, calibration figure | done (poor calibration → gate) |
| Stability: repeated dev subsampling, policy ranking, selected-customer overlap, segment rankings, alt dev-split seeds, simple vs complex | `week3.dev_stability` | full-suite; results recorded, never used for reselection | `results/week3/stability.json`, report §6 | done (Jaccard 0.32; dev optimism documented) |
| Personalization gate per plan §19 thresholds; refusal reported. **AMENDMENTS #3:** the gate candidate was selected on held-out results and criteria spanned both learners — exploratory, not a clean prespecified single-candidate test; refusal robust (both learners fail precision + calibration independently) | `week3.personalization_gate`, `week3.GATE` thresholds; `tests/test_gate_coherence.py` (contract for the corrected protocol, xfail-strict) | `tests/test_week3_gate.py` (7 criteria pass/fail paths incl. cost veto) | `results/week3/gate.json`, report §8 | done — **FAIL → refusal** (reframed per AMENDMENTS #3) |
| Cost/margin sensitivity: grid, break-evens, preferred policy by scenario, uncertainty effect | `week3.cost_sensitivity` | `test_break_even_arithmetic` | `results/week3/cost_sensitivity.json`, report §9, `cost_sensitivity.csv` | done |
| Final decision memo (product-facing, decision first) | — | — | `reports/final_decision_memo.md` | done |
| Tableau-ready extracts: 7 contract-checked aggregates + data dictionary (in data/README) + manifest + checksums, no customer-level fields | `src/hillstrom/tableau_extract.py` | `tests/test_extract_contract.py` (schemas, banned columns, manifest-vs-disk) | `results/week3/extracts/` (7 CSVs + manifest.json) | done |
| Final technical report: design→decision with confirmatory/exploratory separation | — | — | `reports/week3_final_technical_report.md` | done |
| Reproducibility + final audit: clean-room rerun, fixed seeds, locked deps, deterministic splits, no leakage, tests green, metrics regenerate, README matches evidence | `Makefile` chain; clean-room rerun executed before final commit (single-commit history makes this unverifiable from git — internal audit §5; bit-identical reruns independently reproduced by the audit) | 145 tests (143 passed, 2 xfail-strict gate-coherence contracts per AMENDMENTS #3); ruff; mypy | `reports/internal_audit.md` (independent audit + external review; remediation in AMENDMENTS #3) | done |
| PLAN_COVERAGE complete (code/test/result/report/status per plan section) | this file | — | — | done |
| Portfolio + résumé summary (verified metrics only) | — | — | `reports/portfolio_summary.md` | done |
| Compact Tableau decision dashboard (§23.9) | `dashboard/hillstrom_email_decision.twb` — workbook skeleton authored from the extract contract; **rendering unvalidated** (no Tableau in the build environment; see `dashboard/README.md`) | `tests/test_tableau_workbook.py` (well-formed XML; references all 7 extracts) | `dashboard/`, `results/week3/extracts/` | done (workbook skeleton; rendering unvalidated) |
| Boundaries: no evaluation peeking before freeze, no policy change after evaluation, no dashboards proliferation, nothing pushed/deployed | single-use evaluation enforced by orchestration order | split/gate tests | `freeze_manifest.json` pins code hashes matching HEAD (audit-verified); freeze and evaluation artifacts share commit `e2eb681` — ordering is enforced by orchestration and hash-pinning, not by separate git commits | done |
