-- Experiment-analysis view: clean customers joined to the frozen split manifest.
CREATE OR REPLACE VIEW v_experiment_analysis AS
SELECT
    c.customer_id,
    c.recency,
    c.history_segment,
    c.history_segment_code,
    c.history,
    c.mens,
    c.womens,
    c.zip_code,
    c.newbie,
    c.channel,
    c.segment,
    c.arm_code,
    c.visit,
    c.conversion,
    c.spend,
    m.split
FROM clean_customers c
JOIN policy_split_manifest m USING (customer_id);

CREATE OR REPLACE VIEW v_arm_counts AS
SELECT segment, arm_code, split, count(*) AS n
FROM v_experiment_analysis
GROUP BY 1, 2, 3;
