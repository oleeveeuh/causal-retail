-- SQL contract checks. Every check writes one row to data_quality_results;
-- hillstrom.db.run_quality_gate() raises DataQualityError on any FAIL so that
-- contract violations fail loudly instead of silently propagating.
CREATE OR REPLACE TABLE data_quality_results AS
WITH c AS (SELECT * FROM clean_customers),
counts AS (
    SELECT (SELECT count(*) FROM raw_hillstrom) AS n_raw,
           (SELECT count(*) FROM c) AS n_clean
),
arms AS (SELECT arm_code, count(*) AS n FROM c GROUP BY 1)
SELECT * FROM (
    -- 001: raw row count matches the pinned dataset contract
    SELECT
        '001' AS check_id, 'raw_row_count_matches_contract' AS check_name,
        'row_count' AS category, 'ERROR' AS severity,
        CASE WHEN counts.n_raw = {{expected_rows}} THEN 'PASS' ELSE 'FAIL' END AS status,
        printf('raw rows = %d, expected = {{expected_rows}}', counts.n_raw) AS detail,
        abs(counts.n_raw - {{expected_rows}})::BIGINT AS failure_rows
    FROM counts
    UNION ALL
    -- 002: clean row count equals raw row count
    SELECT
        '002', 'clean_row_count_matches_raw', 'row_count', 'ERROR',
        CASE WHEN counts.n_clean = counts.n_raw THEN 'PASS' ELSE 'FAIL' END,
        printf('clean rows = %d, raw rows = %d', counts.n_clean, counts.n_raw),
        abs(counts.n_clean - counts.n_raw)::BIGINT
    FROM counts
    UNION ALL
    -- 003: customer_id uniqueness (duplicate experimental units)
    SELECT
        '003', 'customer_id_unique', 'unit_of_observation', 'ERROR',
        CASE WHEN count(*) = count(DISTINCT customer_id) THEN 'PASS' ELSE 'FAIL' END,
        printf('rows = %d, distinct customer_id = %d', count(*), count(DISTINCT customer_id)),
        (count(*) - count(DISTINCT customer_id))::BIGINT
    FROM c
    UNION ALL
    -- 004: missingness in any column
    SELECT
        '004', 'no_missing_values', 'missingness', 'ERROR',
        CASE WHEN sum(
            (recency IS NULL)::INT + (history_segment IS NULL)::INT
            + (history IS NULL)::INT + (mens IS NULL)::INT + (womens IS NULL)::INT
            + (zip_code IS NULL)::INT + (newbie IS NULL)::INT + (channel IS NULL)::INT
            + (segment IS NULL)::INT + (visit IS NULL)::INT + (conversion IS NULL)::INT
            + (spend IS NULL)::INT
        ) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'null cells across all clean columns (must be 0)',
        coalesce(sum(
            (recency IS NULL)::INT + (history_segment IS NULL)::INT
            + (history IS NULL)::INT + (mens IS NULL)::INT + (womens IS NULL)::INT
            + (zip_code IS NULL)::INT + (newbie IS NULL)::INT + (channel IS NULL)::INT
            + (segment IS NULL)::INT + (visit IS NULL)::INT + (conversion IS NULL)::INT
            + (spend IS NULL)::INT
        ), 0)::BIGINT
    FROM c
    UNION ALL
    -- 005: every normalized raw line parses into exactly 12 comma-separated fields
    SELECT
        '005', 'field_count_after_normalization', 'parse_integrity', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'lines whose comma count != 11 after label normalization',
        count(*)::BIGINT
    FROM raw_hillstrom
    WHERE len(string_split(normalize_line(line_text), ',')) <> 12
    UNION ALL
    -- 006: treatment labels valid
    SELECT
        '006', 'treatment_labels_valid', 'treatment_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'count(segment NOT IN (No E-Mail / Mens E-Mail / Womens E-Mail))',
        count(*)::BIGINT
    FROM c
    WHERE segment NOT IN ('No E-Mail', 'Mens E-Mail', 'Womens E-Mail')
    UNION ALL
    -- 007: arm_code mapping covers every label
    SELECT
        '007', 'arm_code_mapping_complete', 'treatment_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where arm_code IS NULL',
        count(*)::BIGINT
    FROM c
    WHERE arm_code IS NULL
    UNION ALL
    -- 008: visit binary domain
    SELECT
        '008', 'visit_binary', 'outcome_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where visit not in {0,1}',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(visit, -1) NOT IN (0, 1)
    UNION ALL
    -- 009: conversion binary domain
    SELECT
        '009', 'conversion_binary', 'outcome_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where conversion not in {0,1}',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(conversion, -1) NOT IN (0, 1)
    UNION ALL
    -- 010: spend nonnegative
    SELECT
        '010', 'spend_nonnegative', 'outcome_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where spend < 0',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(spend, -1) < 0
    UNION ALL
    -- 011: recency valid range [1, 12]
    SELECT
        '011', 'recency_valid_range', 'covariate_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where recency not in [1,12]',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(recency, -1) NOT BETWEEN 1 AND 12
    UNION ALL
    -- 012: history valid range (0, 3500]
    SELECT
        '012', 'history_valid_range', 'covariate_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where history <= 0 or > 3500',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(history, -1) <= 0 OR coalesce(history, -1) > 3500
    UNION ALL
    -- 013: mens/womens binary domain
    SELECT
        '013', 'category_flags_binary', 'covariate_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where mens or womens not in {0,1}',
        count(*)::BIGINT
    FROM c
    WHERE coalesce(mens, -1) NOT IN (0, 1) OR coalesce(womens, -1) NOT IN (0, 1)
    UNION ALL
    -- 014: cross-field - every customer shops at least one category
    SELECT
        '014', 'category_coverage_nonzero', 'cross_field', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where mens = 0 AND womens = 0',
        count(*)::BIGINT
    FROM c
    WHERE mens = 0 AND womens = 0
    UNION ALL
    -- 015: channel labels valid
    SELECT
        '015', 'channel_labels_valid', 'covariate_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'count(channel NOT IN (Phone / Web / Multichannel))',
        count(*)::BIGINT
    FROM c
    WHERE channel NOT IN ('Phone', 'Web', 'Multichannel')
    UNION ALL
    -- 016: zip labels valid (source spelling 'Surburban' preserved)
    SELECT
        '016', 'zip_labels_valid', 'covariate_domain', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'count(zip_code NOT IN (Surburban / Urban / Rural))',
        count(*)::BIGINT
    FROM c
    WHERE zip_code NOT IN ('Surburban', 'Urban', 'Rural')
    UNION ALL
    -- 017: cross-field - history_segment bin consistent with history value
    SELECT
        '017', 'history_bin_consistent_with_history', 'cross_field', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where history_segment_code disagrees with history value bins',
        count(*)::BIGINT
    FROM c
    WHERE history_segment_code <> (
        CASE
            WHEN history < 100 THEN 1
            WHEN history < 200 THEN 2
            WHEN history < 350 THEN 3
            WHEN history < 500 THEN 4
            WHEN history < 750 THEN 5
            WHEN history < 1000 THEN 6
            ELSE 7
        END
    )
    UNION ALL
    -- 018: cross-field - conversion=1 implies visit=1
    SELECT
        '018', 'conversion_implies_visit', 'cross_field', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where conversion = 1 AND visit = 0',
        count(*)::BIGINT
    FROM c
    WHERE conversion = 1 AND visit = 0
    UNION ALL
    -- 019: cross-field - spend > 0 if and only if conversion = 1
    SELECT
        '019', 'spend_conversion_consistent', 'cross_field', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'rows where (spend > 0) != (conversion = 1)',
        count(*)::BIGINT
    FROM c
    WHERE (coalesce(spend, 0) > 0) <> (coalesce(conversion, 0) = 1)
    UNION ALL
    -- 020: treatment-arm counts within 1% of n/3 (sanity; formal SRM test in diagnostics)
    SELECT
        '020', 'arm_counts_balanced', 'randomization', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'arms whose count deviates from n/3 by more than 1% of n',
        count(*)::BIGINT
    FROM arms, counts
    WHERE abs(arms.n - counts.n_clean / 3.0) > 0.01 * counts.n_clean
    UNION ALL
    -- 021: split manifest covers every customer exactly (missing or orphaned)
    SELECT
        '021', 'split_manifest_covers_all', 'split_integrity', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'customers without a manifest row (or manifest rows without a customer)',
        count(*)::BIGINT
    FROM (
        SELECT customer_id FROM clean_customers
        EXCEPT
        SELECT customer_id FROM policy_split_manifest
        UNION ALL
        SELECT customer_id FROM policy_split_manifest
        EXCEPT
        SELECT customer_id FROM clean_customers
    )
    UNION ALL
    -- 022: split manifest unique per customer
    SELECT
        '022', 'split_manifest_unique', 'split_integrity', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'customer_ids appearing more than once in the manifest',
        count(*)::BIGINT
    FROM (
        SELECT customer_id FROM policy_split_manifest
        GROUP BY customer_id HAVING count(*) > 1
    )
    UNION ALL
    -- 023: per-arm development share equals 0.6 within 0.005
    SELECT
        '023', 'split_stratified_60_40', 'split_integrity', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'arms whose development share deviates from 0.6 by more than 0.005',
        count(*)::BIGINT
    FROM (
        SELECT arm_code,
               avg(CASE WHEN split = 'development' THEN 1.0 ELSE 0.0 END) AS dev_share
        FROM policy_split_manifest
        GROUP BY arm_code
    )
    WHERE abs(dev_share - {{dev_fraction}}) > 0.005
    UNION ALL
    -- 024: split labels valid
    SELECT
        '024', 'split_labels_valid', 'split_integrity', 'ERROR',
        CASE WHEN count(*) = 0 THEN 'PASS' ELSE 'FAIL' END,
        'count(split NOT IN (development / evaluation))',
        count(*)::BIGINT
    FROM policy_split_manifest
    WHERE split NOT IN ('development', 'evaluation')
);
