# Internal Audit — Independent Verification of the Hillstrom Email Experiment Repository

**Auditor:** independent adversarial review (no involvement in building the repo).
**Date:** 2026-11-13. **Scope:** full repository at commit `e2eb681` (4-commit history,
clean working tree at audit start).
**Revision 2 (2026-11-13, after external review):** two MAJOR gate-protocol findings
added (F-6, F-7) plus observations O-7/O-8; gate-related verdicts, judgment call 7,
and the sign-off revised accordingly. See §6 for what changed and why the original
pass missed them.
**Revision 3 (2026-11-13):** remediation executed and committed alongside this
report — see "Remediation status" in §6. Numerical artifacts verified byte-identical
after remediation (hash sweep unchanged); test suite now 145 (143 passed, 2
xfail-strict gate-coherence contracts). **Method:** independent recomputation from
`data/raw/hillstrom.csv` and the DuckDB clean table/manifest with throwaway scripts in
`/tmp` (repo stats functions were *not* used for any number I verified); git forensics;
source reading; test/lint/typecheck runs; determinism reruns; one sanctioned mutation
test (reverted byte-exact, verified against HEAD hash). Repo artifacts were left
unchanged (git status clean after all reruns).

---

## 1. Verdict table

### Audit dimensions

| Dim | Claim audited | Verdict | Key evidence |
|---|---|---|---|
| **A. Governance/ordering** | Plan committed before any results artifact | **VERIFIED** | Commit `21f3270` (13:52:44) contains *only* ANALYSIS_PLAN.md (518 lines); all results/reports files enter history in exactly one commit each — nothing was committed and later altered (`git log --name-only` sweep) |
| | AMENDMENTS entries complete & truthful | **VERIFIED** (with caveat) | Both rows carry original/revised spec, reason, contrasts-viewed flag, status; §1's degeneracy claim independently reproduced (P95 = P99 = \$0 at 99.097% zeros); caveat: temporal claims are not git-provable — see F-6/CV-1 |
| | Freeze manifest precedes evaluation | **VERIFIED (content), DISCREPANCY (git claim)** | `freeze_manifest.json` pins code SHA-256 of learners/policies/ope/crossfit — all four match worktree **and** `HEAD` byte-for-byte; pins seeds, capacity, best-uniform arm (1, dev IPW mens 1.3998 > womens 1.1005), GBM params, business rule text, gate thresholds. But PLAN_COVERAGE's "freeze commit precedes evaluation artifacts" is false — both files are in the same commit `e2eb681` (F-4) |
| | Evaluation single-use | **VERIFIED (data usage) — REVISED: gate protocol fails** | `grep` for `evaluation`/`policy_split_manifest` in week2.py/diagnostics.py: docstring mention only; week3.py orchestration: heterogeneity → freeze → learners → stability → single evaluation pass (`week3.py:735-757`). **But** the gate's candidate (best learner) is chosen *by* held-out results (`week3.py:486-488`) and its seven criteria span two different learners — see §6, F-6/F-7 |
| **B. Data integrity** | Dataset contract | **VERIFIED** | Own-code recompute: 64,000 rows × 12 cols; arms 21,306/21,307/21,387; zero missingness; domains exact (recency 1–12, history 29.99–3345.93, binaries {0,1}); conversion ⇔ spend>0 (0 violations), conversion ⇒ visit (0), mens/womens cover all (neither=0); SHA-256 + size match `data/README.md`, `config.DATASET`, `provenance.json`, and the `raw_hillstrom` guard column; mirror byte-identity re-verified live (fetched mirror 1 → identical hash) |
| | Label-comma normalization lossless | **VERIFIED** | Raw layer stores verbatim lines incl. quotes (spot-checked); 3,167 quoted lines = 1,859 bin-6 + 1,308 bin-7 rows exactly; clean layer parses 64,000 × 12 fields (check 005); history values unaffected |
| **C. Split integrity** | Hash-scheme split reproducible | **VERIFIED** | Own md5 reimplementation of `030_split.sql` + seed 20261113: **0 mismatches** across all 64,000 customers; per-arm dev floors 12,783/12,784/12,832; totals 38,399/25,601; no overlap, full coverage |
| | Outcome-independence | **VERIFIED** | SQL uses only `customer_id`, `arm_code`, seed; `tests/test_split_db.py:72` rewrites **all** post-treatment columns and asserts an identical manifest — meaningful, not tautological |
| **D. Statistical correctness** | Nine headline contrasts | **VERIFIED** | All 9 estimates, SEs, p-values reproduced at **0.0 relative error**; spend CIs match at 0.0 rel. error under Welch–Satterthwaite t (df 36,671/40,065/41,585); proportions use unpooled Wald (correct for a contrast) |
| | Holm within separate families | **VERIFIED** | Hand step-down Holm reproduces all 9 adjusted p-values exactly; cross-checked against statsmodels; pooled-family Holm would give different values (e.g. womens conv 6.2e-4 vs reported 3.1e-4), so families demonstrably never pooled |
| | Estimand definitions (§4–§5) | **VERIFIED** | ITT on all assigned (64,000); zeros included; per-1,000 and relative-vs-comparator present; visit consistently called visit/site-return, never retention (grep clean) |
| | MDE (§10), no retrospective power | **VERIFIED** | MDEs reproduced exactly from control moments ((z_.975+z_.8)·SE); `power_means`/`power_proportions` defined but **never called** on data; all "retrospective power" grep hits are disclaimers |
| | CUPED | **VERIFIED** | Own pooled θ = 0.0012754870, ρ = 0.0217290, variance ratio 0.9995279 — all match to the last digit; adjusted effects/SEs match; promotion impossible at ρ≈0.02 ("not promoted" justified) |
| | IPW/DR policy values | **VERIFIED (no_email exactly; learners end-to-end)** | Own-code no_email IPW = 0.702024139682043**7** vs repo …38 (diff 1e-16); conversion IPW exact; Kish ESS = matched count reproduced (8,523); my full re-fit of the frozen T-learner (same seeds/params) reproduces mens_all IPW **exactly** (1.0728) — end-to-end learner→ranking→OPE path independently confirmed |
| | Gate arithmetic (§19) | **VERIFIED per criterion — REVISED: gate incoherent across criteria** | All 7 criteria recomputed from evaluation.json/gate.json: 1.09240>1.08990 ✓; LCL −0.24863 → fail ✓; ESS 8518≥3000 ✓; Spearman 0.321<0.50 & 4/9=0.444<0.5 → fail ✓; 3/5≥3 ✓; 1.0≥0.8 ✓; −0.24863×0.20−0.05 = −0.0997 → fail ✓; failed_criteria list matches; paired bootstrap shares indices (`week3.py:413-425`). **But** value/CI/calibration/ESS use the held-out-selected X-learner while the subgroup criterion always uses the T-learner (`week3.py:447-451,520-521`) and stability counts the per-rep winner of *either* learner (`week3.py:286-289`) — see §6, F-6/F-7 |
| **E. Leakage/roles** | Outcomes never in encoders/features/diagnostics/rankings | **VERIFIED** | `encode_covariates` emits exactly the 9 pre-treatment columns (`dictionary.py:79-96`); POLICY_FEATURES = pre-treatment list; diagnostics use `encode_covariates` (`diagnostics.py:218`); SMD table has 18 rows = 9 features × 2 arms, no outcomes; enforcing tests exist and bite (`test_config_dictionary.py`, dictionary `validate_field_roles`) |
| | Heterogeneity/stability dev-only | **VERIFIED** | `heterogeneity_summary(dev)` and `dev_stability(dev)` at `week3.py:739/752` — neither receives the eval frame; stability.json matches the code (20 subsamples + 3 alt seeds, Jaccard over t_learner top-sets) |
| **F. Calibration/falsification** | A/A from 2,000 splits | **VERIFIED** | Own rerun with a different seed: FP rates 0.052/0.049/0.0595 vs repo 0.0465/0.041/0.049 (MC sd 0.0049 — all within 2 sd of nominal and of each other); spend KS p 0.76 vs repo 0.72; my run reproduces the same **empty conversion decile** (decile 7 count 0) and lattice discreteness (36/101 atoms in my run vs 19/69 in repo — atom *visits* are seed-dependent, discreteness is structural) |
| | Discreteness argument | **VERIFIED (sound)** | With ~0.6% conversion incidence the half-split p-value lives on a few dozen atoms; decile/KS GOF necessarily rejects (zero cells). Judging FP rate vs MC-binomial sd + coverage is the statistically correct criterion. Not an excuse |
| | Negative controls / shuffled treatment | **VERIFIED (recomputed)** | My Welch recomputation of history/recency "effects": 1.953(2.486), 1.654(2.459), 0.0239(0.0340), 0.0182(0.0339) — all match metrics.json; shuffled-treatment \|z\| ≤ 1.15 recorded and plausible |
| **G. Claims vs evidence** | Every number in README/reports/PLAN_COVERAGE | **VERIFIED with 4 exceptions** | All headline numbers trace to artifacts (detailed sweep in §3 below); exceptions = findings F-1..F-5 (report-text errors; none touch inference or the decision) |
| | Causal-language discipline | **VERIFIED — REVISED in part (see §6)** | Generalization bounded to randomized population (all reports); mechanism decomposition labeled "NOT a total causal effect"; no observed profit/ROI (§21 respected — economics consistently labeled assumed); no personalization claims in Week 2 artifacts; "retention" absent. **Revised:** the "prespecified gate / applied verbatim" language (README:13,80; portfolio_summary:14,29; final_decision_memo:30; technical_report:110,143; PLAN_COVERAGE:73) is unsupported per F-6/F-7 |
| **H. Engineering** | 140 tests / ruff / mypy | **VERIFIED** | `make test`: **140 passed** at audit time; ruff: all checks passed; mypy: no issues in 25 files. After remediation (Rev 3): 145 tests — 143 passed + 2 xfail-strict gate-coherence contracts; ruff/mypy still clean |
| | Tests bite (mutation) | **VERIFIED** | Holm multiplier corrupted (+0.001) → `test_multiplicity.py` fails 2 tests; reverted byte-exact (hash matches `HEAD:src/hillstrom/stats/multiplicity.py`); suite green again |
| | Determinism | **VERIFIED** | `make db diagnostics week2`: all 17 week1/week2 artifacts bit-identical after rerun. `make week3`: **all 15 week3 artifacts bit-identical**, including freeze_manifest and the gate decision string (the "expected variance sources" showed zero variance). git status clean throughout |
| | SQL gate fails loudly | **VERIFIED** | 7 corruption variants each raise `DataQualityError` with the specific expected check id (`test_quality_gate_loud.py:20-55,61`); 24 checks in `sql/050` cover all claimed categories (row count, dup ids, missingness, domains, arm balance, split integrity, cross-field identities) |

### Implementer judgment calls

| # | Call | Verdict | Auditor's assessment |
|---|---|---|---|
| 1 | Winsorization P99.5/P99.9 after viewing contrasts | **VERIFIED — acceptable** | Honest disclosure (admission against interest, increases credibility); P95/P99 = \$0 degeneracy independently reproduced; caps match raw data exactly; primary estimand and confirmatory contrasts untouched; labeled [E] everywhere it appears; amendment has all five required fields |
| 2 | Practical thresholds "\$1.00 / 1.0pp / 0.5pp" declared before contrasts | **CANNOT VERIFY (temporal), values VERIFIED reasonable** | WEEK2_PARAMS first appears in the Week-2 commit (not Week 1), so git cannot confirm pre-contrast declaration; within-run program order supports it (`week2.py:860` precision before `:864` contrasts) plus the control-moments-only test. Values are sensible: \$1.00 spend ≈ 1.5% of mean history; 1.0pp visit and 0.5pp conversion are conservative vs baseline rates (10.6%, 0.57%). No selection depended on them |
| 3 | Causal forest omitted (dev-only diagnostics) | **VERIFIED — sound** | Plan §14 makes it optional; spend heterogeneity absent (6 Holm-adjusted omnibus p-values ≥ 0.59); decision recorded in freeze manifest before evaluation; outcome (refusal) shows no sign the omission helped any preferred conclusion |
| 4 | Business rule concretized in Week 3 | **VERIFIED — acceptable with caveat** | Plan named the category, not the form; the exact rule (mens ∧ history ≥ \$200; womens-only ∧ ≥ \$200) is documented verbatim in the freeze manifest (`business_rule` = function docstring) + pinned by code hash, before evaluation. It slightly undermines the "prespecified" label in the strict sense (thresholds chosen during implementation), but the rule *underperformed* (0.886 vs mens-all 1.090), so no conclusion leans on it. Caveat noted in §2 (OBSERVATION) |
| 5 | Uniform campaigns ranked by T-learner CATE | **DISCREPANCY (minor) — documented but sensitivity unexamined** | Documented in `policies.py:100-103`; pinned via manifest code hash but **not stated in the manifest text itself**. I ran the missing sensitivity (own refit): mens_all IPW under alternative rankings — X-learner tau 1.1350 (+0.062), T+X average 1.0420 (−0.031), history-naive 0.9890 (−0.084); Jaccard overlap 0.50–0.87. Uniform-Mens remains best policy under every alternative tried; the gate refusal is robust (the +0.002 x-vs-uniform margin is inside this noise, but the gate failed on unambiguous criteria anyway). Repo should state this sensitivity (F-7) |
| 6 | A/A uniformity via FP rate + coverage for binaries | **VERIFIED — sound** | See dimension F. This is correct statistics, not an excuse |
| 7 | Gate thresholds operationalized (ESS ≥ 3000, Spearman ≥ 0.50, 3/5, 80%) | **VERIFIED — declared, mostly reasonable; REVISED per F-6/F-7** | Declared in `week3.py:65-73` (GATE) and frozen in the manifest `gate_thresholds`; values are conservative in effect — they rejected the implementer's own models. Weaknesses: ESS threshold could never bind (O-6); 3/5 passes with 2/5 negative segments; and — per Revision 2 — the criteria are stitched across two candidates with the candidate chosen on held-out data, so the *gate as a whole* is not the prespecified single-candidate test it is described as |
| 8 | CUPED promotion rule (ρ > 0.05 ∧ VR > 0.005) | **VERIFIED — declared in code, moot** | Hard-coded at `week2.py:281` (not in config.WEEK2_PARAMS — trivial); applied symmetrically to all three outcomes; at ρ = 0.022 promotion was arithmetically impossible, so the rule's provenance has zero decision impact |

---

## 2. Findings (severity-ranked)

No BLOCKER.

### MAJOR *(added in Revision 2 — post external review; decision-neutral but protocol-breaking)*

**F-6. The gate selects the "best" learner using the held-out data it is supposed to
merely test.** Expected per plan §15 (`ANALYSIS_PLAN.md:323-329`): development data
for model selection; evaluation data used once for final comparison. Found:
`best_learner = max(("t_learner","x_learner"), key=lambda n: point[n]["spend_dr"])`
(`week3.py:486-488`) — the winner is chosen *by* the held-out DR value, and every
learner-specific criterion (value, paired-difference CI, calibration, ESS, cost) is
then evaluated on that post-hoc winner. Consequences: (i) evaluation data perform
selection; (ii) the selected learner's CI does not account for the max-of-two
selection (anti-conservative); (iii) the gate is not a clean prespecified test of one
frozen candidate. Aggravating: the freeze manifest pins hashes for
learners/policies/ope/crossfit.py but **not week3.py**, so the selection rule itself
is not hash-pinned; no artifact (config, manifest, GATE dict) names a learner
beforehand. Mitigating: the rule was deterministic and committed; the selection gap
here is small (T 1.0730 vs X 1.0924); *both* learners fail the LCL criterion
(T: −$0.0176, CI [−$0.247, +$0.230]; X: +$0.0018, CI [−$0.249, +$0.272]), so the
refusal is robust to this defect. Remediation: amendment + reframe (see §6); for
future work, preselect one learner on development data or test each frozen candidate
separately under multiplicity control.

**F-7. The seven reported gate criteria are not all evaluating the same policy.**
Expected: one gate, one candidate. Found: value/CI/calibration/ESS/cost use the
held-out-selected X-learner; the subgroup criterion always uses **T-learner**
differences, hardcoded at `week3.py:447-451` and consumed regardless of the selected
learner at `week3.py:520-527`; the stability criterion counts whichever of T/X wins
each development repetition (`week3.py:286-289`) rather than tracking one frozen
learner. `tests/test_week3_gate.py:15-49` reproduces this structure rather than
catching it (its fixture supplies calibration for both learners identically and
`segment_difference_t_vs_uniform` as a standalone dict). The stability criterion is
at least dev-only (a coherence defect, not leakage). "All criteria applied verbatim"
(`reports/week3_final_technical_report.md:110`, `week3.py:479`,
`PLAN_COVERAGE.md:73`) is therefore unsupported. Remediation: same-learner gate
(every criterion computed for one development-frozen candidate) + tests requiring
frozen learner identity and cross-criterion consistency.

### MINOR

**F-1. Technical report §9 mischaracterizes where no-email wins.**
Expected: an accurate description of the 17 no-email-preferred scenarios. Found:
"all at margin ≤ 0.20 with cost ≥ \$0.25" (`reports/week3_final_technical_report.md:132`).
Actual (`cost_sensitivity.json.scenarios`): the 17 scenarios have margins {0.2×6, 0.3×5,
0.4×3, 0.5×3} and costs {0.25×5, 0.50×12} — 11 of 17 are *not* low-margin; the true
common factor is contact cost ≥ \$0.25 (dominated by \$0.50). README's "no-email
preferred only in low-margin, high-cost scenarios" has the same defect (e.g. margin
0.5/cost \$0.50/cap 64k → no-email). Scenario *arithmetic* itself verified correct
(break-evens, 31/48 counts, central-scenario net \$0.0741). Remediation: correct both
sentences; no decision impact (in all 17 cells every email policy is net-negative, so
"don't send" is the right call there).

**F-2. Week-2 report §1 MDE interpretation is inverted.**
Expected: "powered for threshold = MDE ≤ threshold." Found: all three rows say "No"
and the text claims the design "would *not* reliably detect effects at the declared
practical thresholds" (`reports/week2_confirmatory_analysis.md:18-27`). That is false:
MDE \$0.315 < \$1.00, 0.84pp < 1.0pp, 0.20pp < 0.5pp — the design resolves all three
declared thresholds (a \$1.00 spend effect is ~8.9 SEs from null). metrics.json is
correct and contradicts the report (`mde_exceeds_practical_threshold: false` ∀);
the Week-2 decision memo and portfolio summary state the correct reading
("reliably resolves effects down to ~\$0.32"). Remediation: fix §1's verdict column
and sentence; the confirmatory inference itself is untouched.

**F-3. Week-2 report §3 mislabels the base of the M−W relative effects.**
Column defined as "effect ÷ comparator-arm moment", and metrics.json stores exactly
that (0.321, 0.207, 0.418). The report instead prints +53%, +29%, +64% — which are
effect ÷ **control-arm** moments (0.3454/0.6528 etc.) — labeled "+53% of Womens",
"+29% of Womens" (`reports/week2_confirmatory_analysis.md:48,56,64`). Remediation:
print the comparator-based values (or relabel the column "vs control mean").

**F-4. PLAN_COVERAGE overstates the git-level freeze evidence.**
"git history (freeze commit precedes evaluation artifacts)" (`PLAN_COVERAGE.md:81`) is
false: `freeze_manifest.json` and `evaluation.json` entered history in the **same**
commit `e2eb681`. The freeze discipline *is* demonstrable — but from manifest content
(code hashes = HEAD, verified), not from git ordering. Remediation: reword to cite the
hash pinning and orchestration order (or, in future work, make a separate freeze
commit).

**F-5. Decision memo mislabels the unit of a net-value figure.**
"capacity-constrained Men's Email nets ≈ \$0.075 per **contacted** customer"
(`reports/final_decision_memo.md:43-44`): \$0.0741 is per **assigned** customer
(net = incremental × margin − cost × treated_share over 25,601); per contacted
recipient it is ≈ \$0.19. Remediation: relabel.

### OBSERVATION

**O-1. Uniform-policy ranking sensitivity is unexamined in the repo** (judgment call 5):
my refit shows the T-learner ranking choice moves mens_all's held-out IPW by
−\$0.08…+\$0.06 vs reasonable alternatives; every decision in the repo is robust to
this, but the report should say so. The freeze manifest pins the ranking only via the
policies.py code hash, not in text.

**O-2. "No duplicates" claim is ID-level and vacuous by construction.** With
`customer_id` = line number, check 003 cannot fail. 6,562 full-record duplicates exist
in the raw data (expected: coarse fields, anonymous rows) — worth one sentence in
`data/README.md`, not an error.

**O-3. `load_split()` always loads both frames** (`week3.py:81-98`): the evaluation
frame is read from the DB at step [1/7] and discarded unused. No leakage (verified by
code reading and grep), but "the evaluation set is read exactly once" is loose —
*used* exactly once would be accurate.

**O-4. `newbie = 1` for every customer with `history > 0` semantics conflict.** All
32,144 newbies have strictly positive 12-month "history" (min overall \$29.99). This
is a source-data semantics quirk (history likely spans a longer window for newbies);
the data dictionary presents the two fields without noting the tension.

**O-5. "Clean-room rerun executed before final commit"** (`PLAN_COVERAGE.md:78`) is
unverifiable from a single-commit history — however, my own reruns reproduce every
artifact bit-identically, which is the substantive claim.

**O-6. Gate ESS criterion could never bind** (OBSERVATION under judgment call 7):
Kish ESS = matched count ≈ 8,500 for every capacity-filling policy; a 3,000 threshold
is structurally inert. Harmless here (refusal carried by other criteria).

**O-7. The "uniform" comparator is itself CATE-targeted, so the framing
"personalization vs uniform" overstates what was tested.** `mens_all`/`best_uniform`
under capacity rank recipients by T-learner CATE (`policies.py:110-115`,
`uniform_priority` at :42-48) and treat the top 10,000. The held-out comparison is
therefore *two-arm personalized selection vs CATE-ranked single-message targeting* —
not personalization vs a genuinely uniform campaign. This follows from plan §16's own
ambiguous wording ("Rank customers using development-selected policy"), and my O-1
sensitivity analysis quantifies how much the comparator's value depends on that
ranking (−$0.08…+$0.06). The full-sample randomized result still supports Men's
Email as the strongest average effect, but the capacity-constrained analysis does
not, by itself, prove that targeting lacks value. Reports never disclose that the
"uniform" policies' recipient sets are model-ranked (technical report §6 says only
"treats its top 10,000"). Remediation: state the ranking provenance wherever the
comparison is described.

**O-8. Plan §23 deliverable 9 ("Compact Tableau decision dashboard") is not
delivered and has no PLAN_COVERAGE row.** `dashboard/` remains a placeholder
("Placeholder for the Week 3 deliverable…"); what exists is the contract-checked
extract layer (`results/week3/extracts/`, 7 CSVs + manifest — verified genuine).
README's repository map ("dashboard/ | Tableau outputs (placeholder; **built only in
Week 3** …)") implies otherwise. Remediation: build the workbook or narrow all claims
to "seven Tableau-ready extracts" and add an explicit coverage row for §23.9.

---

## 3. Independent recomputation appendix

All values below computed by the auditor from `data/raw/hillstrom.csv` / DuckDB with
throwaway code (scipy/numpy/duckdb), not by calling repo statistics functions.

### 3.1 Nine headline contrasts vs `results/week2/metrics.json`

| Contrast | Estimate (auditor) | Estimate (repo) | Rel diff | SE (auditor) | SE (repo) | Rel diff | p (auditor) | p (repo) | Rel diff |
|---|---|---|---|---|---|---|---|---|---|
| M−C spend | 0.7698271559 | 0.7698271559 | 0.0 | 0.14524656025 | 0.14524656025 | 0.0 | 1.1638e-07 | 1.1638e-07 | 0.0 |
| W−C spend | 0.4244122159 | 0.4244122159 | 0.0 | 0.13033285853 | 0.13033285853 | 0.0 | 1.1294e-03 | 1.1294e-03 | 2.3e-15 |
| M−W spend | 0.3454149400 | 0.3454149400 | 0.0 | 0.15961741484 | 0.15961741484 | 0.0 | 3.0469e-02 | 3.0469e-02 | 0.0 |
| M−C visit | 0.07658956365 | 0.07658956365 | 0.0 | 0.003385808355 | 0.003385808355 | 0.0 | 2.7077e-113 | 2.7077e-113 | 0.0 |
| W−C visit | 0.04523310659 | 0.04523310659 | 0.0 | 0.003234386358 | 0.003234386358 | 0.0 | 1.9230e-44 | 1.9230e-44 | 0.0 |
| M−W visit | 0.03135645706 | 0.03135645706 | 0.0 | 0.003607916315 | 0.003607916315 | 0.0 | 3.5921e-18 | 3.5921e-18 | 0.0 |
| M−C conv | 0.006805006520 | 0.006805006520 | 0.0 | 0.0009208511755 | 0.0009208511755 | 0.0 | 1.4693e-13 | 1.4693e-13 | 0.0 |
| W−C conv | 0.003111057511 | 0.003111057511 | 0.0 | 0.0008226578153 | 0.0008226578153 | 0.0 | 1.5575e-04 | 1.5575e-04 | 0.0 |
| M−W conv | 0.003693949009 | 0.003693949009 | 0.0 | 0.0009951388324 | 0.0009951388324 | 0.0 | 2.0563e-04 | 2.0563e-04 | 0.0 |

**Max relative discrepancy: 2.3e-15 (p-value), 0.0 for every estimate and SE.** The
repo's claimed 1e-8 tolerance is met with 7 orders of magnitude to spare. Spend CIs
reproduce at 0.0 rel. error under Welch–Satterthwaite t critical values (df = 36,671 /
40,065 / 41,585) — my initial z-based check differed by ≤ 2.8e-4, confirming the repo
uses the (correct) t interval.

### 3.2 Holm (hand step-down, cross-checked with statsmodels)

Primary family (m=3): 3.4914e-07 / 2.2588e-03 / 3.0469e-02 — matches repo exactly.
Secondary family (m=6): 1.6246e-112 / 9.6149e-44 / 1.4369e-17 / 4.4079e-13 /
3.1150e-04 / 3.1150e-04 — matches repo exactly. Pooled-9 Holm would give different
values (e.g. 5.8191e-07, 6.2300e-04), proving the two families were never combined.

### 3.3 CUPED (spend, pooled θ, own code)

θ = 0.001275487033, ρ = 0.021729000144, variance ratio 0.999527850552 (=
1−ρ² exactly) — all equal to metrics.json to the last printed digit. Adjusted
contrasts: 0.767335775553 / 0.422302585606 / 0.345033189947; SEs 0.145215113836 /
0.130309609977 / 0.159571566288 — all match.

### 3.4 MDE (control moments, own code)

Spend M−C: 0.3145420755102081 (repo identical); visit 0.008361539429547775
(identical); conversion 0.002048069804192255 (identical). Relative effects 1.1793 /
0.6502 / 0.7214 — identical.

### 3.5 Off-policy evaluation (evaluation split, e = 1/3, own code via DuckDB join)

- no_email spend IPW: **0.7020241396820437** vs repo 0.7020241396820438 (diff 1e-16)
- no_email conversion IPW: **0.005741963204562322** — exact match
- Kish ESS (no_email) = matched count = **8,523** — matches
- mens_all IPW via my own re-fit of the frozen T-learner (same seeds/GBM params):
  **1.0728** vs repo 1.0728342642865516 — exact (end-to-end learner→ranking→IPW path
  independently reproduced; Jaccard of treated sets = 1.000)
- Ranking sensitivity (repo did not examine): X-learner ranking 1.1350, T+X average
  1.0420, history-naive 0.9890 — see O-1
- Gate arithmetic: all seven criteria recomputed; three failures (LCL −0.2486,
  Spearman 0.3212 + monotone 4/9, LCL-net −0.0997) reproduce gate.json exactly

### 3.6 A/A calibration rerun (own seed 987654321, 2,000 control-half splits)

FP rates 5.20% / 4.90% / 5.95% (spend/visit/conversion) vs repo 4.65% / 4.10% / 4.90%;
all within 2 MC sd (0.49pp) of nominal 5%. Spend p-values continuous (2,000 unique),
KS-uniform p = 0.76 (repo 0.72). Conversion p-values lattice-discrete (36 atoms in my
run vs 19 in repo; atom visits are seed-dependent) — including a **zero count in the
same decile (7th)** in both runs. Coverage ≈ 94–95% under z intervals. The repo's
discreteness argument is confirmed, not excused.

### 3.7 Data contract & split (own code)

SHA-256 `0e589332…91aece`, 3,964,977 bytes (match provenance record *and* a live
re-download of pinned mirror 1); 64,000 × 12; arm counts 21,306/21,307/21,387; SRM
χ² = 0.2025, p ≈ 0.904 (recomputed); four SMDs spot-recomputed exactly (e.g. recency
Mens 0.006831532454…); split re-derived from the md5 scheme with **0/64,000
mismatches**; P95 = P99 = \$0, P99.5 = 68.37135, P99.9 = 243.66049 (winsorization
caps match to the cent).

---

## 4. Sign-off

**(a) Does the work conform to ANALYSIS_PLAN.md? YES WITH QUALIFICATIONS** *(revised
in Revision 2)*. Every plan section I could test against artifacts is implemented as
specified: estimand hierarchy and Holm families (§4–§6), pre-treatment role
discipline (§7–§8), diagnostics before contrasts (§9–§10), confirmatory estimation
with adjustment/CUPED as supplements (§11), declared resampling with prohibited
methods absent (§12–§13), amendments properly logged with truthful disclosures
(§1, §13), honest split with pinned code (§15–§16), single-use evaluation *data
discipline* with known propensities (§17), falsification suites (§20), scenario-only
economics with no profit/ROI claims (§21), decision matrix respected (§22, §24),
scope limits respected (§25). The qualifications: **§15/§16/§19 are only partially
conformed** — the gate selects its candidate on held-out results (F-6), applies
criteria stitched across two learners (F-7), and its comparator "uniform" policy is
itself CATE-ranked (O-7); the "prespecified gate applied verbatim" characterization
is unsupported. Deviations otherwise: report-text errors (F-1..F-5), one overstated
traceability claim (F-4), the substituted §23.9 deliverable (O-8). None of these
changes estimation, inference, or the decision — but the gate's *narrative* must be
corrected, not just its prose.

**(b) Are the reported numbers trustworthy? YES.** All nine confirmatory contrasts,
both Holm families, CUPED, MDEs, relative effects, negative controls, winsorization
caps, the no_email IPW/ESS, the full T-learner pipeline, the gate arithmetic, and the
break-evens reproduce under independent recomputation — at 0.0 relative error for
estimates/SEs and ≤ 2.3e-15 for p-values. Every artifact regenerates bit-identically.
The five report-text number issues (F-1..F-5) are presentation errors in prose
documents, each contradicted by the underlying machine-readable artifacts, which are
correct.

**(c) Is the personalization refusal justified? YES on the decision, NO on the
"clean prespecified gate" narrative** *(revised in Revision 2)*. The refusal itself
is robust: *neither* frozen learner shows a resolved held-out advantage — T-learner
−$0.0176 [−$0.247, +$0.230], X-learner +$0.0018 [−$0.249, +$0.272] — so the
conclusion does not depend on which learner the flawed selection rule picked.
Calibration fails for both (T Spearman 0.39, X 0.32, both far below 0.50), and the
cost criterion fails for the selected learner under even optimistic economics.
Development-data optimism (100% subsample wins → ~$0 held-out) and top-set
instability (Jaccard 0.32) were honestly reported against interest. **But** the
corrected statement is the reviewer's reframing: *"Neither frozen uplift learner
showed a resolved held-out advantage over the capacity-constrained single-message
(CATE-ranked) targeting policy; deployment was refused."* It is NOT correct to say a
coherent, prespecified single-candidate gate produced this outcome (F-6, F-7), nor
that "personalization failed" in general — the comparator was already
model-targeted (O-7), so what failed is *these two learners' two-arm targeting
relative to CATE-ranked single-message targeting*, on this holdout, once.

**(d) Is this defensible as portfolio work? YES, with caveats.** Strengths: genuine
pre-analysis-plan governance including an admission-against-interest amendment;
independently reproducible statistics at machine precision; loud-failure data
contract; externally verifiable provenance (mirror re-fetch verified); a refusal
outcome reported against interest (even though it arrived via a selection-contaminated
rule — F-6/F-7); bit-identical determinism; 145 tests (statistics tests verified to
bite via mutation; gate-coherence contracts added in remediation). Caveats a
reviewer should hear: 2008-era data, two-week window,
no cost/margin fields (all economics are labeled assumptions); single-use evaluation
cannot be repeated by design; the uniform-policy capacity ranking choice has ~\$0.06
unexamined-until-now sensitivity (O-1); the small prose errors F-1..F-5 should be
corrected before presenting; the freeze is content-pinned, not git-order-pinned
(F-4). None of these undermines the central claims.

---

## 5. Could not verify (with reasons)

1. **Temporal "before contrasts / before evaluation" claims at the process level**
   (AMENDMENTS #1 viewed-status, #2 pre-contrast declaration, freeze-before-evaluation
   as an event in time, "clean-room rerun executed before final commit"). Reason: the
   entire project was committed in four same-day commits that bundle code and
   results; git cannot attest to local ordering. Mitigating evidence: program order in
   `week2.py`/`week3.py`, control-moments-only and banned-key tests, manifest code
   hashes matching HEAD, and two admission-against-interest disclosures. I classify
   these as consistent-but-not-provable.
2. **Three-mirror byte-identity claim as a historical event.** Reason: I verified the
   pinned hash against the live first mirror and the local file (identical), but I
   cannot re-run the original acquisition-time check on all three mirrors as of the
   original moment. The substantive claim (file identity) is verified for one mirror
   today.
3. **Upstream instrumentation of visit/conversion/spend** (how the vendor measured
   outcomes in 2008). Reason: no documentation exists in the source; inherently
   unverifiable; correctly listed as a repo limitation.
4. **Historical test counts** ("82 passed" at Week 1, "104" at Week 2). Reason: test
   counts are not reconstructible per-commit without checking out intermediate states;
   current count (140) verified. Plausible increments (22 and 36 added), not audited
   historically.

---

## 6. Addendum — Revision 2 (post external review)

An external reviewer identified two gate-protocol defects this audit originally
missed; both were independently re-verified against the code before adoption.

**What changed.** (i) Two MAJOR findings added (F-6: held-out learner selection,
`week3.py:486-488`; F-7: gate criteria stitched across the T- and X-learner,
`week3.py:447-451/520-527/286-289`, reproduced by `tests/test_week3_gate.py`). (ii)
Observations O-7 ("uniform" comparator is itself CATE-targeted) and O-8 (§23.9
dashboard deliverable substituted, `dashboard/` still a placeholder) added. (iii)
Verdict rows revised: Evaluation single-use (data-usage discipline vs gate protocol),
Gate arithmetic (per-criterion arithmetic vs cross-candidate coherence), causal/
claims language ("prespecified gate / applied verbatim" appears in 8 places and is
unsupported), judgment call 7. (iv) Sign-off (a) downgraded to "YES WITH
QUALIFICATIONS"; (c) and (d) reworded. The verdict table now also records that the
freeze manifest pins `learners/policies/ope/crossfit.py` but **not** `week3.py`,
where the selection rule lives.

**What did not change.** The decision and every number. The refusal stands because
both learners fail the paired-difference criterion independently of the selection
defect, calibration fails for both, and the cost criterion fails for the selected
learner — the F-6/F-7 defects are decision-neutral, which is also why the original
per-criterion arithmetic verification did not surface them.

**Why the original audit missed it.** The audit verified (1) each criterion's
arithmetic *given* the reported best learner, and (2) the single-*use* data
discipline (no evaluation outcomes before the evaluation phase). It did not ask the
two questions that matter for a prespecified-gate claim: *is every criterion
evaluating the same frozen candidate?* (no — F-7) and *was the candidate chosen
without reference to the test data?* (no — F-6). A gate whose candidate is
`argmax` over held-out results is anti-conservative even when every arithmetic step
is exact. Also missed: the full-sample/capacity framing issue (O-7) — O-1 documented
that the "uniform" arms are CATE-ranked and quantified the sensitivity, but did not
escalate what that means for the "personalization vs uniform" claim; and §23.9's
dashboard deliverable was accepted as "extracts" without noting the substitution
(O-8).

**Recommended remediation** (concurring with the external review; the holdout is
consumed and must not be reopened):

1. Preserve all numerical artifacts as-is.
2. Add an amendment (AMENDMENTS.md §-style entry) documenting held-out learner
   selection and mixed-candidate gate criteria, with confirmatory/exploratory status
   set accordingly.
3. Reframe every affected claim to: *neither frozen uplift learner showed a resolved
   held-out advantage over the capacity-constrained single-message targeting policy;
   deployment was refused.*
4. Remove "prespecified gate applied verbatim" and broad "personalization failed"
   language (8 locations listed in §1, row G).
5. Disclose the comparator's T-learner ranking wherever the policy comparison is
   described (technical report §6, extracts dictionary).
6. Correct F-1..F-5 (MDE verdicts, M−W relative-effect bases, no-email scenario
   characterization, per-contacted vs per-assigned unit, PLAN_COVERAGE freeze-commit
   claim).
7. Build the Tableau workbook or narrow all claims to "seven Tableau-ready
   extracts", and add a §23.9 coverage row.
8. Future evaluations: preselect one learner on development data and compute every
   gate criterion for that same candidate.
9. Add tests requiring frozen learner identity before evaluation, same-learner
   consistency across all gate criteria, and explicit comparator-ranking provenance.

### Remediation status (Revision 3 — executed and committed the same day)

All nine items executed; the holdout was **not** reopened and every numerical
artifact under `results/` is byte-identical to the pre-remediation state
(verified by a full SHA-256 sweep before commit):

1. Artifacts preserved — no pipeline rerun; hash sweep clean.
2. AMENDMENTS #3 added: held-out learner selection, mixed-candidate criteria,
   CATE-ranked comparator, exploratory status, corrected finding wording.
3. Reframed finding in README, technical report §10, decision memo, portfolio
   summary: *neither frozen uplift learner showed a resolved held-out advantage
   over the capacity-constrained single-message targeting policy; deployment
   refused.*
4. "Prespecified gate / applied verbatim" language removed or caveated at all
   previously listed locations, including the week3.py comment.
5. Comparator ranking provenance disclosed (technical report §6, README,
   decision memo; asserted by a live test).
6. F-1..F-5 corrected (MDE verdicts now "Yes"; M−W relatives now 32%/21%/42% of
   Womens; no-email scenarios characterized by cost ≥ $0.25; $0.075 relabeled
   per assigned customer; PLAN_COVERAGE freeze-commit claim fixed to
   hash-pinning evidence).
7. Workbook attempted: `dashboard/hillstrom_email_decision.twb` skeleton (7
   extract data sources, worksheet placeholders), **rendering unvalidated** —
   no Tableau in the environment; claims narrowed accordingly in README,
   dashboard/README, PLAN_COVERAGE (§23.9 row added).
8. Corrected protocol documented for future evaluations (AMENDMENTS #3 +
   module docstring).
9. `tests/test_gate_coherence.py` added: explicit-prespecified-candidate and
   same-candidate-across-criteria contracts (strict-xfail — they fail against
   the shipped gate by design and will XPASS-fail the suite if the protocol is
   implemented without removing the amendment marker), plus a live
   ranking-provenance test. `tests/test_tableau_workbook.py` added (2 tests).
   Suite: 143 passed, 2 xfailed; ruff and mypy clean.

---

*Audit scratch scripts: `/tmp/audit_b_data.py`, `/tmp/audit_d_stats.py`,
`/tmp/audit_f_aa.py`, `/tmp/audit_j5_ranking.py` (reproducible with the repo's
.venv; seeds documented inline). No repository file other than this report was
created or modified; the temporary mutation was reverted and verified against the
HEAD hash; `git status` is clean.*
