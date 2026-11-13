-- Typed clean layer, parsed deterministically from the immutable raw lines.
-- Known quirk: history_segment labels for bins 6-7 are CSV-quoted and contain
-- literal commas ("6) $750 - $1,000", "7) $1,000 +"). normalize_line() removes
-- exactly those label commas (and the now-redundant quote characters, which
-- occur only around this field in the source file) so every line splits into
-- 12 fields; the raw layer keeps the original bytes. The 005 quality check
-- enforces the resulting field count. history_segment_code (1-7) is the
-- analytical encoding.
CREATE OR REPLACE MACRO normalize_line(t) AS
    replace(
        replace(replace(t, '$750 - $1,000', '$750 - $1000'), '$1,000 +', '$1000 +'),
        '"', ''
    );

CREATE OR REPLACE TABLE clean_customers AS
WITH fields AS (
    SELECT
        line_no,
        split_part(normalize_line(line_text), ',', 1)  AS f1,
        split_part(normalize_line(line_text), ',', 2)  AS f2,
        split_part(normalize_line(line_text), ',', 3)  AS f3,
        split_part(normalize_line(line_text), ',', 4)  AS f4,
        split_part(normalize_line(line_text), ',', 5)  AS f5,
        split_part(normalize_line(line_text), ',', 6)  AS f6,
        split_part(normalize_line(line_text), ',', 7)  AS f7,
        split_part(normalize_line(line_text), ',', 8)  AS f8,
        split_part(normalize_line(line_text), ',', 9)  AS f9,
        split_part(normalize_line(line_text), ',', 10) AS f10,
        split_part(normalize_line(line_text), ',', 11) AS f11,
        split_part(normalize_line(line_text), ',', 12) AS f12
    FROM raw_hillstrom
)
SELECT
    line_no                            AS customer_id,
    CAST(f1 AS SMALLINT)               AS recency,
    f2                                 AS history_segment,  -- label, commas normalized
    CAST(regexp_extract(f2, '^[0-9]+', 0) AS INTEGER) AS history_segment_code,
    CAST(f3 AS DECIMAL(10,2))          AS history,
    CAST(f4 AS UTINYINT)               AS mens,
    CAST(f5 AS UTINYINT)               AS womens,
    f6                                 AS zip_code,
    CAST(f7 AS UTINYINT)               AS newbie,
    f8                                 AS channel,
    f9                                 AS segment,
    CASE f9
        WHEN 'No E-Mail'   THEN 0
        WHEN 'Mens E-Mail' THEN 1
        WHEN 'Womens E-Mail' THEN 2
    END                                AS arm_code,
    CAST(f10 AS UTINYINT)              AS visit,
    CAST(f11 AS UTINYINT)              AS conversion,
    CAST(f12 AS DECIMAL(10,2))         AS spend
FROM fields;
