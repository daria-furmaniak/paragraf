-- Chunks of legal acts with their embeddings (stage 1 baseline).
CREATE TABLE IF NOT EXISTS chunks (
    id              BIGSERIAL PRIMARY KEY,
    act_id          TEXT        NOT NULL,          -- e.g. 'kodeks-pracy'
    source_eli      TEXT        NOT NULL,          -- e.g. 'DU/2026/1245'
    chunking        TEXT        NOT NULL,          -- strategy name, e.g. 'fixed-1000-200'
    chunk_index     INTEGER     NOT NULL,          -- position within the act for this strategy
    content         TEXT        NOT NULL,
    page_start      INTEGER,
    page_end        INTEGER,
    embedding_model TEXT        NOT NULL,          -- e.g. 'voyage-4'
    embedding       VECTOR(1024) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (act_id, chunking, embedding_model, chunk_index)
);

-- Approximate nearest neighbour index for cosine distance.
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
