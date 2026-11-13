-- Immutable raw layer: verbatim lines from the checksum-pinned CSV.
-- Rows are inserted once by hillstrom.db._load_raw; this file only defines the table.
CREATE TABLE IF NOT EXISTS raw_hillstrom (
    line_no        INTEGER,      -- 1-based data-line number == customer_id
    line_text      VARCHAR,      -- verbatim CSV line (never normalized in place)
    source_file    VARCHAR,
    source_sha256  VARCHAR,
    loaded_at      TIMESTAMP
);
