# Week 2 Report — Confirmatory Experiment Analysis

**Population:** all 64,000 randomized customers (full randomized sample permitted for
arm-level effects per `ANALYSIS_PLAN.md` §15; the frozen evaluation split is untouched).
**Status markers:** [C] = confirmatory (prespecified, fixed before contrasts);
[E] = exploratory or secondary robustness.
Machine-readable source of truth: `results/week2/metrics.json`.

---

## 1. Precision and MDE (rendered before any contrast) [C]

Control arm (n = 21,306): mean spend **$0.6528/customer** (SD $11.59), visit rate
**10.62%**, conversion rate **0.573%**. Practical thresholds (declared before contrasts
were rendered; plan §10 left them unspecified — AMENDMENTS #2): **$1.00 spend/customer**,
**1.0pp visit**, **0.5pp conversion**. MDE (α = 0.05, power = 0.80, ~21,300/arm):

| Outcome | MDE (native) | MDE per 1,000 | Practical threshold | Powered for threshold? |
|---|---|---|---|---|
| Spend | $0.315/customer | $315 | $1.00 | Yes |
| Visit | 0.84pp | 8.4 | 1.0pp | Yes |
| Conversion | 0.20pp | 2.0 | 0.5pp | Yes |

Each MDE sits below its declared practical threshold, so the experiment *was* powered
to detect effects at every declared threshold (a $1.00 spend effect, for example, is
~8.9 SEs from null). Observed effects smaller than an MDE would remain **unresolved
evidence, not proof of no effect** (§10). No retrospective power was computed.

## 2. Arm-level summaries (context, not contrasts) [C]

| Arm | n | Mean spend | Visit rate | Conversion rate |
|---|---|---|---|---|
| No E-Mail | 21,306 | $0.6528 | 10.62% | 0.573% |
| Mens E-Mail | 21,307 | $1.4226 | 18.28% | 1.253% |
| Womens E-Mail | 21,387 | $1.0772 | 15.14% | 0.884% |

## 3. Unadjusted treatment effects (primary inference) [C]

Holm-corrected within each family (spend family m=3; secondary family m=6), two-sided
95% intervals. "Rel" = effect ÷ comparator-arm moment.

### Primary family — spend per assigned customer

| Contrast | Effect ($/customer) | 95% CI | Per 1,000 | Rel | Holm p |
|---|---|---|---|---|---|
| Mens − Control | **+$0.770** | [0.485, 1.055] | +$770 | +118% | < 0.0001 |
| Womens − Control | **+$0.424** | [0.169, 0.680] | +$424 | +65% | 0.0023 |
| Mens − Womens | **+$0.345** | [0.033, 0.658] | +$345 | +32% of Womens | 0.031 |

### Secondary family — visit rate (key secondary)

| Contrast | Effect (pp) | 95% CI | Per 1,000 | Rel | Holm p |
|---|---|---|---|---|---|
| Mens − Control | +7.66 | [7.00, 8.32] | +77 visits | +72% | < 0.0001 |
| Womens − Control | +4.52 | [3.89, 5.16] | +45 | +43% | < 0.0001 |
| Mens − Womens | +3.14 | [2.43, 3.84] | +31 | +21% of Womens | < 0.0001 |

### Secondary family — conversion (repeat-purchase) rate

| Contrast | Effect (pp) | 95% CI | Per 1,000 | Rel | Holm p |
|---|---|---|---|---|---|
| Mens − Control | +0.68 | [0.50, 0.86] | +6.8 | +119% | < 0.0001 |
| Womens − Control | +0.31 | [0.15, 0.47] | +3.1 | +54% | 0.0003 |
| Mens − Womens | +0.37 | [0.17, 0.56] | +3.7 | +42% of Womens | 0.0003 |

**Reading (plan §22 decision matrix):** spend effect positive and resolved **and**
site-return effect positive and resolved for both emails ⇒ **strong launch evidence**,
with Mens E-Mail the best uniform campaign. Secondary significance plays no role in
reaching this conclusion (§6).

## 4. Regression adjustment [C]

Fully interacted ANCOVA (pooled-centered pre-treatment covariates: recency, history,
mens, womens, newbie, channel dummies, zip dummies), HC1 robust SEs. Estimates match
unadjusted results closely — exactly what randomization balance predicts:

| Spend contrast | Unadjusted | Adjusted | Δ |
|---|---|---|---|
| Mens − Control | $0.770 | $0.766 | −$0.004 |
| Womens − Control | $0.424 | $0.425 | +$0.001 |
| Mens − Womens | $0.345 | $0.340 | −$0.005 |

Visit/conversion adjusted estimates are likewise within ~0.1pp (metrics.json §
`regression_adjusted`). Adjusted results supplement, and do not replace, the
unadjusted primary inference.

## 5. CUPED precision adjustment [C]

Historical (12-month) spend as precision variable, pooled θ.

| Outcome | ρ(Y, history) | θ | Empirical variance reduction | Verdict |
|---|---|---|---|---|
| Spend | 0.022 | 0.0013 | 0.05% | **Not promoted** |
| Visit | 0.065 | 0.0001 | ~0% | Not promoted |
| Conversion | 0.029 | 0.0000 | ~0% | Not promoted |

Pre/post correlation is near zero (the outcome is 99% zeros), so CUPED adds no usable
precision and is not promoted; treatment estimates are unchanged (e.g. Mens−Control
spend $0.770 → $0.767). Point estimates move by ≤ $0.003, confirming stability.

## 6. Stratified bootstrap [C]

Customer-level resampling within arms, 2,000 reps, seed 20261113, percentile intervals;
0 failed replications.

| Spend contrast | Bootstrap CI | Analytical CI | Width ratio |
|---|---|---|---|
| Mens − Control | [0.475, 1.047] | [0.485, 1.055] | 1.005 |
| Womens − Control | [0.171, 0.688] | [0.169, 0.680] | 1.011 |
| Mens − Womens | [0.017, 0.660] | [0.033, 0.658] | 1.028 |

Bootstrap and analytical intervals agree; no sign reversals.

## 7. Randomization inference [C]

Sharp null (no effect for any customer), 2,000 label permutations preserving exact arm
counts, seed 20261113:

| Contrast (spend) | Permutation p | Asymptotic p |
|---|---|---|
| Mens − Control | 0.0005 | 0.0001 |
| Womens − Control | 0.0055 | 0.0011 |
| Mens − Womens | 0.0155 | 0.0305 |

All permutation p-values agree with asymptotic inference in direction and magnitude;
conclusions are unchanged under finite-sample randomization inference.

## 8. Spend robustness

- **Two-part mechanism decomposition** [C, descriptive — conditions on post-treatment
  purchase, NOT a total causal effect]: the Mens−Control spend effect is essentially all
  **purchase-probability** (+0.776 of +0.770; spend-per-purchaser component ≈ $0.00).
  Womens−Control: +0.355 probability component, +0.070 conditional component.
  *Business meaning: emails recruit additional purchasers rather than raising basket size.*
- **Winsorized sensitivity** [E — percentile parameters fixed post-hoc after the
  P95/P99 caps proved degenerate under 99.1% zero share; AMENDMENTS #1]: P99.5 cap $68 →
  Mens−Control +$0.344 [0.242, 0.447]; P99.9 cap $244 → +$0.659 [0.435, 0.884].
  Direction and significance survive; magnitudes shrink with the tail (heavy spenders
  respond more), consistent with a genuine but tail-amplified effect.
- **log1p transform** [E, secondary]: direction/significance preserved on transformed
  scale (metrics.json `spend_robustness.log1p_transformed`).

The primary recommendation remains **mean spend per assigned customer** (raw dollars).

## 9. A/A calibration and falsification [C]

**A/A (2,000 control-half splits, seed 20261113):**

| Outcome | FP rate @ α=0.05 | 95% CI coverage | Uniformity |
|---|---|---|---|
| Spend (Welch t) | 4.65% | 95.4% | KS p = 0.72 ✓ |
| Visit | 4.10% | 95.9% | lattice — FP-rate criterion ✓ |
| Conversion | 4.90% | 95.1% | lattice (19 atoms) — FP-rate criterion ✓ |

All FP rates lie within 2 Monte-Carlo SDs of nominal. Visit/conversion p-values are
lattice-discrete (69/19 unique values), so KS/decile uniformity is uninformative for
them; calibration is judged by FP rate and coverage, which are nominal
(`calibration.json.discreteness_note`).

**Shuffled-treatment falsification** [C]: after one seeded label permutation, all
contrast |z| ≤ 1.15 — effects collapse toward null. ✓

**Negative-control outcomes** [C]: apparent "effects" on pre-treatment history
(p = 0.43, 0.50) and recency (p = 0.48, 0.59) are null; nothing indicates a
randomization or implementation problem. ✓

## 10. Independent verification [C]

All 27 headline quantities (estimates, SEs, p-values across the 9 contrasts)
recomputed via `scipy.stats.ttest_ind` (Welch) and closed-form Wald/variance formulas:
**all within tolerance; maximum absolute difference 2.6e-18** — agreement to machine
precision (`independent_verification.json`).

## 11. Conclusions

1. Both emails increase two-week spend per assigned customer; **Mens E-Mail** is the
   best uniform campaign (+$0.77/customer, Holm p < 0.0001), ahead of Womens
   (+$0.42). The Mens>Womens difference is positive and resolved under Holm
   (+$0.345, p = 0.031) but its interval starts near zero — a materially weaker
   conclusion than the launch contrasts themselves.
2. Calibration is nominal (A/A, coverage), randomization diagnostics pass, and
   falsification checks collapse — the pipeline produces trustworthy inference.
3. Precision adjustment (regression, CUPED) does not materially change or improve
   estimates; balance at baseline makes adjustment unnecessary here.
4. The observed Mens effect (+$0.77) is below the declared $1.00 practical threshold;
   launch economics therefore depend on margin/contact-cost assumptions, quantified
   in the Week 2 decision memo and the Week 3 cost-sensitivity grid.

**Week 2 checklist** — all requirements pass: estimand registry (9/9, exactly once),
precision report before contrasts, unadjusted + Holm (families separate), regression
adjustment validated on synthetic RCTs, CUPED reported honestly (not promoted),
bootstrap predeclared, randomization inference, spend robustness, 2,000 A/A splits +
falsification + negative controls, technical report + metrics.json + 4 figures + draft
uniform-campaign memo, synthetic known-effect tests (104 tests green), independent
recomputation at strict tolerance, traceability updated. Evaluation split untouched;
no personalization claims; no post-hoc model additions.
