# Week 1 Report — Design Validation

**Scope:** repository foundation, data provenance, SQL data layer, frozen policy
split, and randomization diagnostics. **No treatment-effect contrasts were
computed, displayed, or discussed in this report** (Week 1 boundary).

## 1. Data provenance

- Dataset: IBM / MineThatData "Email Analytics" 64,000-customer randomized
  mailing (Hillstrom dataset), retrieved 2026-11-13 from public GitHub mirrors.
- `hillstrom.csv`: 3,964,977 bytes, SHA-256
  `0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece`, verified
  byte-identical across three independent mirrors before pinning. Raw file is
  checksum-checked at acquisition and again at every database load; it is not
  committed to Git.
- 64,000 rows, one per customer, zero missingness, all domains valid.

## 2. Data quality (SQL gate, 24 checks — all PASS)

Contract checks cover row counts, duplicate units, missingness, treatment
labels, binary outcome domains, nonnegative spend, covariate ranges, arm-count
balance, parse integrity, and cross-field consistency
(conversion ⇔ spend > 0; conversion ⇒ visit; category flags cover every
customer; `history_segment` bins agree with `history` values). Any FAIL raises
`DataQualityError` and aborts the build. Verified loud-failure behavior with
seven synthetic corruption tests.

One source quirk is handled and documented: bins 6–7 of `history_segment` are
CSV-quoted with embedded commas (`"6) $750 - $1,000"`); the immutable raw layer
stores lines verbatim and the typed clean layer applies a documented
normalization, enforced by a dedicated parse-integrity check on every row.

## 3. Frozen policy split

60/40 development/evaluation, stratified by treatment arm, seed
`20261113` (in `hillstrom.config`), deterministic per-arm hash ranking,
assignment written once to the immutable `policy_split_manifest` table:

| Arm | Development | Evaluation | Dev share |
|---|---|---|---|
| Mens E-Mail | 12,784 | 8,523 | 60.001% |
| Womens E-Mail | 12,832 | 8,555 | 60.000% |
| No E-Mail | 12,783 | 8,523 | 60.001% |
| **Total** | **38,399** | **25,601** | 59.998% |

Tests verify: exact no-overlap coverage of all 64,000 customers, per-arm
proportions, reproducibility across rebuilds, seed sensitivity, and that
permuting the outcome columns moves zero customers (no outcome-based
stratification).

## 4. Randomization diagnostics (design validation only)

All diagnostics use pre-treatment covariates and arm counts only. Machine
readable: `results/week1/randomization_diagnostics.json`; figure:
`results/figures/week1_balance_smd.png`.

| Diagnostic | Result | Reading |
|---|---|---|
| Sample-ratio mismatch | chi2 = 0.203, df = 2, p = 0.904 | Arm counts (21,307 / 21,387 / 21,306) consistent with equal thirds |
| Covariate balance (SMD) | max \|SMD\| = 0.014 (Mens), 0.009 (Womens) | All 9 pre-treatment encodings far inside the 0.1 concern band |
| Omnibus balance (multinomial logistic LRT) | chi2 = 11.12, df = 18, p = 0.889 | Covariates jointly do not predict assignment |
| Propensity falsification (5-fold CV) | macro AUC = 0.496; accuracy 33.1% vs 33.3% chance | Assignment is not predictable from pre-treatment features |

**Conclusion:** the randomization looks clean; the design supports proceeding
to confirmatory analysis. Per the plan, covariate adjustment remains
prespecified regardless of these balance results — no adjustment variable was
selected on the basis of balance p-values.

## 5. Verification summary

- Test suite: **82 passed** (estimator behavior vs `scipy` references, Holm
  textbook example + FWER simulation, MDE/power roundtrips, bootstrap arm
  preservation, permutation arm-count preservation, split properties,
  loud-failure gate, dictionary contracts, acquisition checksum discipline,
  real-data integration).
- Lint (ruff): clean. Type check (mypy): clean, 13 source files.
- Pipeline reproducibility: `make acquire db diagnostics test lint typecheck`.

## 6. Remaining risks and ambiguities

1. **No native customer identifier** — `customer_id` is the checksum-pinned
   line number; deterministic for this exact file, documented in
   `data/README.md`.
2. **Zip label `"Surburban"` (sic)** — preserved as-is from the source; only a
   category label, no analytical impact.
3. **Dataset vintage** — the experiment is from 2008; findings will generalize
   to the randomized population only, with limited external validity for
   modern email delivery (documented interpretation constraint, not fixable).
4. **Outcome window** — the two-week window is an attribute of the source data;
   we cannot audit how visit/conversion/spend were instrumented upstream.
5. Redistribution rights rest on the dataset's status as a publicly released
   benchmark; the raw file stays out of Git as a precaution regardless.

## 7. Week 1 checklist

| Requirement | Status |
|---|---|
| Repository structure incl. Makefile, lock file, .gitignore | PASS |
| Deterministic acquisition or documented fallback | PASS |
| Provenance record (source, date, size, SHA-256, redistribution, schema, row count) | PASS |
| Data dictionary with post-treatment prohibitions | PASS |
| Immutable raw + typed clean + analysis view + split manifest + quality table | PASS |
| SQL checks (9 required categories) failing loudly | PASS (24 checks; 7 corruption tests) |
| Deterministic 60/40 arm-stratified split with recorded counts | PASS (38,399/25,601) |
| SRM + SMD + omnibus + propensity falsification, no contrasts | PASS (§4) |
| Machine-readable outputs + diagnostic figure | PASS |
| Statistical utilities implemented + unit-tested | PASS (estimators, Holm, MDE/power, bootstrap, permutations, SMD, CIs) |
| QA: deterministic loading, schema/domain, split reproducibility, bootstrap/permutation preservation, Holm example, MDE sanity, no post-treatment policy features | PASS (82 tests) |
| README + PLAN_COVERAGE | PASS |
| No treatment contrasts computed | PASS (enforced by test on diagnostics output) |

**Week 1 is complete; the repository is ready for Week 2.**
