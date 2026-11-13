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

## Week 2 — confirmatory analysis: planned, not started

Estimand registry, MDE/precision report, unadjusted + adjusted + CUPED
estimation, bootstrap, randomization inference, spend robustness, A/A
calibration, falsification, confirmatory report — all **planned** for Week 2.
Per the Week 1 boundary, no treatment contrasts exist anywhere in this
repository yet.

## Week 3 — heterogeneity, policy learning, decision: planned, not started
