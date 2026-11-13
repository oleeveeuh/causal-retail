-- Frozen 60/40 development/evaluation policy split.
-- Deterministic: per-arm customers ranked by md5(customer_id || seed);
-- the lowest floor(dev_fraction * n_arm) become development. Stratified by
-- treatment arm only -- no outcome appears in this file. The seed is injected
-- from hillstrom.config.SEEDS['split']; the manifest is immutable once built.
CREATE TABLE IF NOT EXISTS policy_split_manifest (
    customer_id INTEGER,
    arm_code    TINYINT,
    split       VARCHAR
);

INSERT INTO policy_split_manifest
WITH ranked AS (
    SELECT
        customer_id,
        arm_code,
        row_number() OVER (
            PARTITION BY arm_code
            ORDER BY md5(CAST(customer_id AS VARCHAR) || '-{{seed}}')
        ) AS rn,
        count(*) OVER (PARTITION BY arm_code) AS n_arm
    FROM clean_customers
)
SELECT
    customer_id,
    arm_code,
    CASE
        WHEN rn <= floor({{dev_fraction}} * n_arm) THEN 'development'
        ELSE 'evaluation'
    END AS split
FROM ranked
WHERE NOT EXISTS (SELECT 1 FROM policy_split_manifest);
