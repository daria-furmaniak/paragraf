-- Metadata for structure-aware chunks (ADR-003). Fixed-size chunks leave these empty.
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS unit_id    TEXT;
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS article    TEXT;
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS paragraph  TEXT;
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS valid_from DATE;  -- NULL: in force since before the "law as of" date
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS valid_to   DATE;  -- NULL: still in force; otherwise exclusive end date

CREATE INDEX IF NOT EXISTS chunks_strategy_idx ON chunks (act_id, chunking, embedding_model);
