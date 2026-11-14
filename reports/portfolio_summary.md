# Portfolio and Résumé Summary

Verified-metrics-only draft (every number below traces to `results/*/metrics.json`).

## Project description

**Causal inference for email marketing: from pre-registered design to a launch
decision.** Planned and executed a complete plan-governed causal analysis of the
64,000-customer Hillstrom three-arm randomized email experiment (SQL/DuckDB data
layers with a 24-check quality gate; randomization diagnostics; pre-registered
confirmatory ITT estimation with family-wise multiplicity control; bootstrap and
randomization inference; A/A calibration and falsification suites; honest sample
splitting with frozen policy manifests; T-/X-learner uplift modeling with IPW and
doubly-robust off-policy evaluation; a declared personalization gate; and
cost/margin sensitivity for the business decision). The analysis correctly refused
uplift-model deployment on held-out evidence and supported a uniform-campaign launch
decision, with every claim traceable to machine-readable artifacts.

## Résumé bullets

- Designed and executed a pre-registered causal analysis of a 64,000-customer
  randomized email experiment; estimated multiplicity-controlled treatment effects
  (+$0.77/customer incremental spend for the winning arm, 95% CI +$0.49…+$1.05,
  Holm p < 0.0001) validated by 2,000-split A/A calibration (empirical
  false-positive rates 4.1–4.9% vs 5% nominal) and independent recomputation to
  machine precision (max diff 2.6e-18).
- Built the offline policy-evaluation layer — frozen manifests, cross-fitted
  doubly-robust estimators with known propensities, stratified bootstrap CIs — and
  applied declared adoption criteria that refused uplift-model deployment
  (held-out advantage +$0.002 for the X-learner and −$0.018 for the T-learner, both
  CIs spanning zero, miscalibrated scores), preventing an unsupported targeting
  launch. Post-audit review documented gate-protocol caveats (AMENDMENTS #3: the
  gate selected the better of two learners on held-out results; the refusal is
  robust to it) — the audit trail itself is part of the deliverable.

## Methods list

Randomized experiments (ITT, SRM tests, standardized mean differences, omnibus
balance, propensity falsification) · MDE/power analysis · Welch/Wald estimators ·
Holm family-wise correction · fully-interacted ANCOVA (HC1) · CUPED · stratified
bootstrap · randomization inference · two-part spend decomposition · winsorization
· A/A testing · negative-control and label-permutation falsification · honest
60/40 sample splitting · cross-fitting · T- and X-learners · IPW/doubly-robust
off-policy evaluation · Kish effective sample size · Qini/AUUC/uplift calibration ·
cost-margin sensitivity and break-even analysis · DuckDB/SQL data quality gates ·
pytest/ruff/mypy engineering discipline.

## Interview talking points

1. **The gate refused its own model.** Development data said personalization won in
   100% of subsamples; the untouched evaluation said +$0.002 with a CI spanning
   zero. The point: predeclared decision rules turn "my model looked good" into a
   falsifiable claim.
2. **Calibration beats ranking.** The X-learner's Qini looked fine, but decile
   calibration (Spearman 0.32) showed scores didn't transfer — ranking metrics are
   diagnostics, not decision criteria.
3. **"Not significant" ≠ "no effect":** MDE was $0.32/customer; effects below that
   remain unresolved evidence, and the report says so rather than claiming nulls.
4. **Zero-inflated outcomes:** 99% of customers spend $0; winsorizing at P95/P99
   caps everything at $0 — robustness parameters must respect the data's structure
   (logged as an amendment, labeled exploratory).
5. **Lattice p-values:** A/A p-value histograms for binary outcomes are discrete
   (~19–69 atoms); KS tests reject perfectly calibrated tests — know when your
   goodness-of-fit test is the wrong tool.

## Limitations statement

Findings come from a single 2008-era 64,000-customer experiment with a two-week
outcome window, no cost/margin fields, and no long-run retention observability.
They generalize to the randomized population (recently-active customers) only.
Spend heterogeneity was undetectable at this sample size; segment estimates are
descriptive. The uniform-vs-personalized comparison used one pre-specified
evaluation pass; repeated-launch dynamics were not observed. No profit or ROI is
claimed — economics are scenario calculations over assumed margins and costs.
