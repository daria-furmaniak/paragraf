# ADR-002: Embedding model for the baseline

- **Status:** Accepted
- **Date:** 2026-12-07
- **Author:** Daria Furmaniak

## Context

Stage 1 builds a deliberately simple RAG baseline and measures its retrieval quality on the golden dataset. It needs an embedding model that:

- handles Polish legal text,
- can be called from both the TypeScript API (query embeddings) and the Python ingestion service (document embeddings),
- adds as little infrastructure as possible.

Options considered:

| Option | Pros | Cons |
| --- | --- | --- |
| Voyage `voyage-4` (API) | One API for TypeScript and Python, no heavy dependencies, multilingual, recommended in the Claude documentation | Another external service and API key |
| `mmlw-roberta-base` (local) | Trained for Polish, strong results for its size on PL-MTEB, free and offline | Adds PyTorch to the project; query embeddings must be computed in Python, so the API would call the ingestion service |
| `Qwen3-Embedding` (local) | Best average score on PL-MTEB | The 8B model is too large for a laptop; smaller variants have the same drawbacks as `mmlw-roberta-base` |

## Decision

- Use **`voyage-4`** with **1024 dimensions** for the baseline.
- Use `input_type: "document"` for chunks and `input_type: "query"` for questions.
- Hide the model behind an `EmbeddingProvider` interface in both services. The model name and dimensions come from configuration (`EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`).
- Store the model name with every embedding, so that vectors from different models are never mixed in one search.

## Consequences

- **Positive:** the simplest architecture for the baseline. Indexing the whole Labour Code (about 150,000 tokens) costs a fraction of a cent.
- **Negative:** retrieval depends on an external API, and the public demo will need its own Voyage key with spend limits.
- **Follow-up:** in stage 2, add `mmlw-roberta-base` as a second `EmbeddingProvider` and compare both models on the golden dataset (recall@5, MRR, cost, latency). The comparison results will be recorded in a separate ADR.
