# Final Technical Report — Hillstrom Three-Arm Email Experiment

Weeks 1–3 complete. Status markers: **[C]** confirmatory (frozen before results),
**[E]** exploratory. Machine-readable sources: `results/week{1,2,3}/` and
`results/week3/extracts/manifest.json`.

## 1. Study design

64,000 recently-active customers randomized 1/3 each to Men's Email, Women's Email,
or No Email; two-week outcome window; intention-to-treat throughout. Unit: customer.
Randomization validated at Week 1 (SRM p = 0.904; max |SMD| 0.014; omnibus balance
p = 0.889; propensity CV AUC 0.496 ≈ chance). Quality gate: 24 SQL contract checks,
all PASS; violations fail loudly (verified by corruption tests).

## 2. Estimands and inference plan [C]

Nine planned contrasts (3 outcomes × 3 arm pairs), registry in
`results/week2/estimands.json`; Holm within two families (spend m=3; visit+conversion
m=6); 95% two-sided intervals; per-1,000 reporting. Primary outcome: mean spend per
assigned customer.

## 3. Confirmatory effects (full randomized sample) [C]

| Contrast | Effect | 95% CI | Holm p |
|---|---|---|---|
| Mens − Control spend | **+$0.770/customer** | [+0.485, +1.055] | < 0.0001 |
| Womens − Control spend | +$0.424 | [+0.169, +0.680] | 0.0023 |
| Mens − Womens spend | +$0.345 | [+0.033, +0.658] | 0.031 |
| Mens − Control visit | +7.66pp | [+7.00, +8.32] | < 0.0001 |
| Womens − Control visit | +4.52pp | [+3.89, +5.16] | < 0.0001 |
| Mens − Womens visit | +3.14pp | [+2.43, +3.84] | < 0.0001 |
| Mens − Control conversion | +0.68pp | [+0.50, +0.86] | < 0.0001 |
| Womens − Control conversion | +0.31pp | [+0.15, +0.47] | 0.0003 |
| Mens − Womens conversion | +0.37pp | [+0.17, +0.56] | 0.0003 |

Per plan §22 (spend positive+resolved AND site-return positive+resolved): **strong
launch evidence; Men's Email is the best uniform campaign.** MDE was $0.315
(α=0.05, power=0.80) vs $1.00 declared practical threshold — effects are
statistically resolved; practical value depends on margin/cost (§8).

Precision adjustment: fully-interacted ANCOVA (HC1) changed estimates by ≤ $0.005;
CUPED with historical spend was **not promoted** (ρ = 0.02 → 0.05% variance
reduction). Bootstrap (2,000 reps) and randomization inference (2,000 permutations)
agree with asymptotic inference. Independent recomputation: 27/27 quantities within
tolerance (max diff 2.6e-18).

## 4. Randomization and calibration checks [C]

2,000 A/A control-half splits: false-positive rates 4.65% / 4.10% / 4.90% (nominal
5%), CI coverage 95.4% / 95.9% / 95.1%; spend p-values uniform (KS p = 0.72);
visit/conversion p-values are lattice-discrete (69/19 atoms) and judged by FP rate +
coverage (documented). Shuffled-treatment falsification collapses (max |z| = 1.15);
negative controls on pre-treatment history/recency null (p = 0.43–0.59).

## 5. Heterogeneity (development data only, n = 38,399) [C]

Omnibus treatment-by-moderator interaction tests (Holm across six prespecified
moderators) find **no spend heterogeneity**: history p_holm = 0.75, recency 1.00,
channel 1.00, newbie 0.59, mens 0.92, womens 1.00. Visit heterogeneity IS present
(newbie p_holm = 0.0025; mens/womens p_holm < 0.0001) — engagement differs by
category affinity, spend response does not measurably. Descriptive spend segments
(e.g. both-category shoppers Mens−Control +$2.43 [+0.67, +4.20]; history-high
+$1.18 [+0.46, +1.91]) are reported with CIs, not ranked for selection.

**Causal forest: not implemented.** Optional per plan §14; the development-only
diagnostics above (no detectable spend-heterogeneity signal beyond noise) do not
support a fourth model family. Decision recorded in `freeze_manifest.json` before
evaluation.

## 6. Policy evaluation (single use of the evaluation split, n = 25,601) [C]

Policies and code frozen in `results/week3/freeze_manifest.json` (includes code
SHA-256 hashes, seeds, hyperparameters, capacity rule, best-uniform selection)
**before** the evaluation set was read. Capacity: 10,000 recipients (top 15.625% of
the full experiment); every policy fills capacity exactly (utilization 1.00).
Cross-fitting: 5 arm-stratified folds, all folds cover all arms. Propensities known
(1/3). DR nuisance models cross-fitted within evaluation.

Held-out policy value (spend/customer, doubly robust, 2,000-rep stratified
bootstrap CIs):

| Policy | Value | 95% CI | Δ vs no-email | Conv./1,000 | ESS |
|---|---|---|---|---|---|
| No email | 0.713 | [0.461, 0.973] | — | 5.8 | 8,523 |
| Womens all (cap) | 0.910 | [0.606, 1.226] | +0.198 | 7.3 | 8,473 |
| Business rule (cap) | 0.886 | [0.633, 1.164] | +0.173 | 8.2 | 8,460 |
| Mens all (cap) | 1.090 | [0.802, 1.401] | **+0.379** [+0.065, +0.671] | 9.6 | 8,454 |
| Best uniform (cap) | 1.090 | [0.802, 1.401] | +0.379 | 9.6 | 8,454 |
| T-learner (cap) | 1.073 | [0.767, 1.416] | +0.360 | 8.7 | 8,524 |
| X-learner (cap) | 1.092 | [0.771, 1.441] | +0.380 | 8.4 | 8,518 |

Best-uniform (dev-selected = Mens) treats its top 10,000 with Mens Email. **All
capacity-constrained arms — including the "uniform" ones — rank recipients by the
T-learner's CATE for that arm** (`policies.py`), so the held-out comparison is
*two-arm personalized selection vs CATE-ranked single-message targeting*, not
personalization vs a genuinely uniform campaign. The X-learner allocates 67.6%
Mens / 32.4% Womens among its treated. Incremental conversions per 1,000 assigned
customers: Mens-all +3.8 vs no-email.

**Development stability (dev-only, never used for reselection)** [C]: learners beat
uniform in 100% of 20 subsamples + 3 alternative dev-split seeds on *development*
IPW (mean 1.55–1.57 vs 1.31) — and then showed nothing on evaluation. Top-10,000
customer overlap across refits: mean Jaccard 0.32 (min 0.20) — the "personalized"
target sets are largely unstable; segment rankings were stable (mean Spearman 0.86).
This is a textbook in-sample optimism demonstration and is reported as such.

## 7. Uplift diagnostics [E — secondary only]

X-learner Qini area 1.27, AUUC 1.94, uplift@capacity-share 2.14 per customer; but
calibration by decile is poor (predicted vs observed Spearman 0.32; 4/9 adjacent
bands monotone; highest-predicted band observed +1.41 vs +2.61 predicted). Ranking
metrics do not override the unsupported held-out policy-value difference (§17/§18).

## 8. Personalization gate (plan §19 thresholds; see AMENDMENTS #3) [C/E]

Best learner (X-learner) vs best uniform:

| Criterion | Result | Pass |
|---|---|---|
| Held-out value exceeds best uniform | +$0.002 (1.0924 vs 1.0899) | ✓ (nominal) |
| Lower 95% bound exceeds best uniform | diff CI [−0.249, +0.272] | **✗** |
| Effective sample size adequate | 8,518 ≥ 3,000 (declared) | ✓ |
| Calibration acceptable | Spearman 0.32 < 0.50; 4/9 monotone | **✗** |
| Not driven by one subgroup | 3/5 segment differences positive | ✓ |
| Direction stable under subsampling | 100% ≥ 80% (dev) | ✓ |
| Cost sensitivity supports value | LCL −0.25 × 20% − $0.05 < 0 | **✗** |

**Protocol caveats (AMENDMENTS #3, found in post-audit review):** the gate's
candidate was selected *by* the held-out DR value — so its interval does not correct
for max-of-two selection — one criterion (subgroups) always used T-learner
differences, and the stability criterion counted the per-rep winner of either
learner. The gate is therefore an exploratory decision rule, not a clean
prespecified single-candidate confirmatory test. The refusal is robust to this:
**both** learners fail the precision criterion independently (T −$0.018,
CI [−$0.247, +$0.230]; X +$0.002, CI [−$0.249, +$0.272]) and calibration fails for
both (Spearman 0.39 / 0.32 vs ≥ 0.50). Contract tests for the corrected protocol:
`tests/test_gate_coherence.py`.

**Gate: FAIL (3 of 7 criteria). Decision: refuse deployment of the uplift models.**
The plan's fallback applies: recommend the best supported policy — **Men's Email**
(CATE-ranked at capacity; full-send uniform at no capacity constraint).

## 9. Cost and margin sensitivity [C, assumed economics]

Net value = incremental spend × margin − contact cost × treated share. Margins
{0.20–0.50}, costs {$0.05–$0.50}, capacities {10k, 20k, 64k} — 48 scenarios. The
preferred policy is Mens-uniform or a learner policy in 31/48 scenarios; **no-email
is preferred in 17/48**, always with contact cost ≥ $0.25 — 12 of them at $0.50
(every margin tested), the other 5 at $0.25 with margins ≤ 0.30. At the central
scenario (30% margin, $0.10 cost): Mens-uniform nets
+$0.075/customer (10k capacity). Break-even for Mens-uniform: contact cost $0.29 at
30% margin, or margin 10.4% at $0.10 cost. Because learner and uniform differences
are within noise, the **recommendation does not change across scenarios where any
email is viable**: among viable campaigns, Mens-uniform is never meaningfully
dominated. Assumptions are scenario parameters, not observed profit; no ROI claimed.

## 10. Final decision

**Launch Men's Email to the recently-active customer base; do not deploy the uplift
models.** Corrected finding: *neither frozen uplift learner showed a resolved
held-out advantage over the capacity-constrained single-message (CATE-ranked)
targeting policy* — T-learner −$0.018 [−$0.247, +$0.230], X-learner +$0.002
[−$0.249, +$0.272] — and uplift calibration failed for both (Spearman 0.32–0.39).
Deployment is refused (AMENDMENTS #3 documents gate-protocol caveats; the refusal
does not depend on them). The full-sample randomized result independently supports
Men's Email as the strongest average effect (§3).

## 11. Limitations

- 2008 dataset era; email-channel dynamics have changed; results generalize to the
  randomized population only.
- Two-week window; long-term retention unobserved (visit ≠ retention, per plan §5).
- No cost/margin data — economics are scenario assumptions.
- Spend heterogeneity: none detected (Holm-adjusted omnibus), so personalization
  had little signal to find; segment point estimates (e.g. both-category shoppers)
  are descriptive and unvalidated.
- Estimation targets ITT of a single send; repeat-send dynamics unobserved.

## 12. Reproducibility

Clean-room path: `make setup acquire db diagnostics week2 week3 extracts test lint
typecheck`. All seeds in `src/hillstrom/config.py`; fixed splits via SQL hash
manifests; Week 2 `metrics.json` verified bit-identical across reruns; freeze
manifest pins code hashes. 145 tests (143 passed; 2 expected-failure
gate-coherence contracts per AMENDMENTS #3), ruff and mypy clean. Post-audit:
independent audit and external review in `reports/internal_audit.md`; remediation
in AMENDMENTS #3. Traceability: `PLAN_COVERAGE.md` (every plan section mapped to
code/test/artifact/status).
