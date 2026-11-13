"""Central configuration: paths, fixed seeds, dataset contract, and feature roles.

All randomness in the project flows through the seeds defined here. Changing a
seed changes results and must be recorded in AMENDMENTS.md.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
DATA_RAW = DATA_DIR / "raw"
DATA_PROCESSED = DATA_DIR / "processed"
RAW_CSV = DATA_RAW / "hillstrom.csv"
DB_PATH = DATA_PROCESSED / "hillstrom.duckdb"
RESULTS_DIR = REPO_ROOT / "results"
REPORTS_DIR = REPO_ROOT / "reports"
FIGURES_DIR = RESULTS_DIR / "figures"
SQL_DIR = REPO_ROOT / "sql"

SQL_DIR.mkdir(exist_ok=True)
for _d in (DATA_RAW, DATA_PROCESSED, RESULTS_DIR, REPORTS_DIR, FIGURES_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Dataset contract (verified against the pinned source file at acquisition
# time and at every database load; see data/README.md and results/week1).
# ---------------------------------------------------------------------------

DATASET: dict[str, str | int] = {
    "name": "IBM / MineThatData email campaign experiment (Hillstrom dataset)",
    "original_source": (
        "Kevin Hillstrom, MineThatData 'Email Analytics' 64,000-customer "
        "randomized mailing, publicly released 2008 as a free uplift benchmark"
    ),
    "retrieval_date": "2026-11-13",
    "expected_size_bytes": 3_964_977,
    "expected_sha256": (
        "0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece"
    ),
    "expected_row_count": 64_000,
    "redistribution": (
        "Publicly released benchmark dataset, verbatim across public mirrors; "
        "kept out of Git as a precaution regardless"
    ),
}

# Checked in order; each was verified to serve the identical byte sequence.
MIRRORS = [
    "https://raw.githubusercontent.com/bilalafzalshafi/hillstrom-email/main/data/raw/hillstrom.csv",
    "https://raw.githubusercontent.com/yifanl6/hillstrom-email-ab-test/master/data/hillstrom.csv",
    "https://raw.githubusercontent.com/bilalafzalshafi/hillstrom-email/master/data/raw/hillstrom.csv",
]

# ---------------------------------------------------------------------------
# Fixed seeds (all stored here; do not sprinkle literals elsewhere)
# ---------------------------------------------------------------------------

SEEDS: dict[str, int] = {
    "split": 20261113,       # 60/40 development/evaluation policy split
    "diagnostics": 20261113, # propensity falsification CV shuffling
    "bootstrap": 20261113,   # Week 2 stratified bootstrap
    "ri": 20261113,          # Week 2 randomization-inference permutations
    "aa": 20261113,          # Week 2 A/A control splits
    "falsification": 20261113, # Week 2 shuffled-treatment falsification
    "crossfit": 20261113,    # Week 3 cross-fitting folds
    "learners": 20261113,    # Week 3 T/X learner base seeds
    "stability": 20261113,   # Week 3 development subsampling
    "ope_bootstrap": 20261113, # Week 3 policy-value bootstrap
    "week3": 20261113,       # Week 3 misc (uplift bands, etc.)
}

# ---------------------------------------------------------------------------
# Week 3 predeclared analysis parameters (frozen before evaluation)
# ---------------------------------------------------------------------------

WEEK3_PARAMS = {
    "capacity_recipients": 10_000,   # plan §16: treat top 15.625% of 64,000
    "crossfit_folds": 5,
    "base_learner": (
        "GradientBoostingRegressor(n_estimators=150, learning_rate=0.05, "
        "max_depth=2, min_samples_leaf=100) - fixed, identical across arms "
        "and learners; no hyperparameter search (budget 0, anti-proliferation)"
    ),
    "subsample_reps": 20,
    "subsample_frac": 0.8,
    "policy_value_bootstrap_reps": 2000,
    "uplift_score_bands": 10,
    #: cost/margin grid for the decision frontier (assumptions, not observed)
    "gross_margins": [0.20, 0.30, 0.40, 0.50],
    "contact_costs": [0.05, 0.10, 0.25, 0.50],
    "capacities": [10_000, 20_000, 64_000],
}

# ---------------------------------------------------------------------------
# Week 2 predeclared analysis parameters (recorded before contrasts rendered)
# ---------------------------------------------------------------------------

WEEK2_PARAMS = {
    "bootstrap_reps": 2000,
    "bootstrap_interval": "percentile",
    "bootstrap_failed_rep_handling": "count_and_report (stat recomputed as NaN)",
    "ri_reps": 2000,
    "ri_statistic": "contrast estimate under sharp null (relabel)",
    "aa_reps": 2000,
    "aa_alpha": 0.05,
    "winsorization": (
        "pooled spend percentiles 99.5 and 99.9 (upper-tail caps; lower "
        "percentiles are degenerate at $0 because ~99.1% of customers spend "
        "nothing - see AMENDMENTS.md #1)"
    ),
    "cuped_covariate": "history (12-month pre-treatment spend, pooled theta)",
    #: declared practical thresholds (plan §10 leaves them unspecified;
    #: declared here before any contrast was rendered)
    "practical_thresholds": {
        "spend_dollars_per_customer": 1.00,
        "visit_percentage_points": 1.0,
        "conversion_percentage_points": 0.5,
    },
    "mde_alpha": 0.05,
    "mde_power": 0.80,
}

SPLIT_DEVELOPMENT_FRACTION = 0.60
SPLIT_LABEL_DEVELOPMENT = "development"
SPLIT_LABEL_EVALUATION = "evaluation"

# ---------------------------------------------------------------------------
# Arm encoding
# ---------------------------------------------------------------------------

CONTROL_LABEL = "No E-Mail"
ARM_CODES = {"No E-Mail": 0, "Mens E-Mail": 1, "Womens E-Mail": 2}
ARM_LABELS = {0: "No E-Mail", 1: "Mens E-Mail", 2: "Womens E-Mail"}
EXPECTED_ARM_PROPORTIONS = {"No E-Mail": 1 / 3, "Mens E-Mail": 1 / 3, "Womens E-Mail": 1 / 3}

# ---------------------------------------------------------------------------
# Field roles (see data/README.md data dictionary; enforced by tests)
# ---------------------------------------------------------------------------

IDENTIFIERS = ["customer_id"]

#: Measured before/at assignment; usable as adjustment and targeting features.
PRE_TREATMENT_COVARIATES = [
    "recency",
    "history",
    "mens",
    "womens",
    "newbie",
    "channel",
    "zip_code",
]

#: Assigned arm.
TREATMENT = "segment"

#: Outcomes of the experiment; downstream of assignment. NEVER usable as
#: targeting features, adjustment covariates, or balance diagnostics.
POST_TREATMENT_OUTCOMES = ["visit", "conversion", "spend"]

#: Analytical encodings derived from pre-treatment fields.
DERIVED_PRE_TREATMENT = ["history_segment", "history_segment_code", "arm_code"]
DERIVED_OTHER = ["split"]

#: Enforced policy feature set: pre-treatment covariates only, by contract.
POLICY_FEATURES = list(PRE_TREATMENT_COVARIATES)

NUMERIC_COVARIATES = ["recency", "history"]
BINARY_COVARIATES = ["mens", "womens", "newbie"]
CATEGORICAL_COVARIATES = {
    "channel": ["channel_web", "channel_multichannel"],   # reference: Phone
    "zip_code": ["zip_urban", "zip_rural"],               # reference: Surburban (sic)
}

QUALITY_RESULTS_TABLE = "data_quality_results"
SPLIT_MANIFEST_TABLE = "policy_split_manifest"
CLEAN_TABLE = "clean_customers"
RAW_TABLE = "raw_hillstrom"
EXPERIMENT_VIEW = "v_experiment_analysis"
