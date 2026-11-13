# Data

## Layout

| Path | Contents | In Git? |
|---|---|---|
| `data/raw/` | Verbatim downloaded source file (never modified in place) | **No** — see redistribution note |
| `data/processed/` | Regenerated DuckDB database (`hillstrom.duckdb`) | No — rebuilt by `make db` |

The database and raw file are fully reproducible from the pinned source; the
checksum-verified acquisition record in `results/week1/provenance.json` is tracked in Git.

## Provenance record

| Field | Value |
|---|---|
| Dataset | IBM / MineThatData email campaign experiment ("Hillstrom dataset") |
| Original source | Kevin Hillstrom, MineThatData "Email Analytics" 64,000-customer randomized mailing (released publicly in 2008 as a free benchmark for uplift modeling) |
| Original creator page | https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html |
| Retrieval route | Public GitHub mirror of the canonical CSV (Kaggle requires authentication and is documented as the manual fallback) |
| Retrieval date | 2026-11-13 |
| File | `data/raw/hillstrom.csv` |
| File size | 3,964,977 bytes |
| SHA-256 | `0e5893329d8b93cefecc571777672028290ab69865718020c78c7284f291aece` |
| Expected rows | 64,000 (one row per customer) |
| Redistribution status | Publicly released benchmark dataset; redistributed verbatim across many public repositories (the acquisition module cross-verified byte-identical copies on three independent mirrors before pinning the checksum). Treated as redistributable, **but the raw file is still excluded from Git** as a precaution. |

### Manual fallback

If automated retrieval fails (no network), download the CSV manually from the Kaggle
mirror ("IBM HPDA Email Uplift" or any canonical `MineThatData` copy), save it to
`data/raw/hillstrom.csv`, then run `make db` — the loader verifies the SHA-256 above and
refuses any file that does not match, so a wrong or corrupted manual download fails loudly.

## Acquisition

`make acquire` (module `hillstrom.acquire`) tries each pinned mirror in order, verifies
the SHA-256 checksum and byte size, and writes the file atomically to `data/raw/hillstrom.csv`.
It is idempotent: an existing file with the matching checksum is reused. Every load into
DuckDB re-verifies the checksum before parsing.

## Known quirks preserved or normalized

- The category label `"Surburban"` (sic) in `zip_code` is the canonical value in the source
  file and is preserved as-is; only analytical code should treat it as "Suburban".
- `history_segment` labels for bins 6–7 are CSV-quoted and contain literal commas
  (`"6) $750 - $1,000"`, `"7) $1,000 +"`). The immutable raw layer stores lines verbatim;
  the typed clean layer's documented normalization removes exactly those label commas
  (`$1,000` → `$1000`) and the now-redundant quote characters (which occur only around
  this field in the source) so every line parses into 12 fields; a dedicated quality
  check (005) enforces that count on every row. The clean layer additionally carries
  `history_segment_code` (1–7).
- There is no native customer identifier; `customer_id` is derived as the 1-based line
  number in the checksum-pinned file (deterministic).

## Data dictionary

Field classifications follow `ANALYSIS_PLAN.md` §8. "Pre-treatment" means measured before
or at the moment of random assignment, unaffected by the assigned arm.

| Field | Type | Classification | Notes |
|---|---|---|---|
| `customer_id` | INTEGER (derived) | Identifier (derived) | 1-based line number in checksum-pinned source file |
| `recency` | SMALLINT | **Pre-treatment covariate** | Months since last purchase, domain [1, 12] |
| `history_segment` | VARCHAR | **Pre-treatment covariate** | Binned 12-month historical spend, bins 1–7 (derived from `history` upstream of the experiment) |
| `history_segment_code` | INTEGER (derived) | Pre-treatment covariate (derived encoding) | 1–7 ordinal of the bin |
| `history` | DECIMAL(10,2) | **Pre-treatment covariate** | Actual 12-month historical spend in dollars, domain (0, 3500] |
| `mens` | UTINYINT | **Pre-treatment covariate** | 1 if customer purchased men's merchandise in prior year |
| `womens` | UTINYINT | **Pre-treatment covariate** | 1 if customer purchased women's merchandise in prior year |
| `zip_code` | VARCHAR | **Pre-treatment covariate** | Geographic category: Urban / Surburban (sic) / Rural |
| `newbie` | UTINYINT | **Pre-treatment covariate** | 1 if no purchase in prior year (new customer) |
| `channel` | VARCHAR | **Pre-treatment covariate** | Purchase channel: Multichannel / Phone / Web |
| `segment` | VARCHAR | **Treatment** | Assigned arm: `Mens E-Mail`, `Womens E-Mail`, `No E-Mail` |
| `arm_code` | TINYINT (derived) | Treatment (derived encoding) | 0 = No E-Mail (control), 1 = Mens E-Mail, 2 = Womens E-Mail |
| `visit` | UTINYINT | **Post-treatment outcome** | 1 if site visited within 2 weeks of send |
| `conversion` | UTINYINT | **Post-treatment outcome** | 1 if purchase completed within 2 weeks of send |
| `spend` | DECIMAL(10,2) | **Post-treatment outcome** | Dollars spent within 2 weeks of send |
| `split` | VARCHAR (derived) | Derived (policy split) | `development` / `evaluation`, assigned 60/40 within each arm by `sql/030_split.sql` |

**Explicit prohibition:** `visit`, `conversion`, and `spend` are **post-treatment**.
They are outcomes of the experiment and are downstream of the assigned arm; they must
never be used as targeting/policy features, as covariates for adjustment, or in any
pre-treatment balance diagnostic. The enforced `POLICY_FEATURES` list in
`hillstrom.config` excludes them, with a test guarding the contract.

## Unit of observation

One row = one customer randomly assigned to one of three arms. 64,000 rows total,
no duplicates, no missingness (verified in the SQL quality gate).
