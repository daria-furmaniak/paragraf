# Evaluations

## Golden dataset

`dataset.jsonl` holds one question per line. Every expected answer was checked against the source text in `data/raw`.

| Field | Meaning |
| --- | --- |
| `id` | Stable identifier, e.g. `kp-001` (Labour Code), `oos-001` (out of scope) |
| `question` | The question, in Polish, as a user would ask it |
| `expected_articles` | Articles that answer it, e.g. `KP art. 36 § 1 pkt 3`; a retrieved chunk from any of them counts as an article hit; empty when the agent must refuse |
| `expected_text` | A short passage that actually answers the question, copied from the source text |
| `reference_answer` | Optional: the correct answer in plain words, for judging generated answers later |
| `type` | Expected behaviour (see below) |
| `as_of` | The date the question is about (law as in force on that day) |
| `must_refuse` | `true` when the agent must say the question is outside its sources |
| `must_not_include` | Optional: fragments that reveal an outdated wording |
| `notes` | Optional: why the expected answer is what it is |
| `tags` | Optional: how the question is phrased, e.g. `colloquial`, `scenario` |

### Question types

| Type | The agent should |
| --- | --- |
| `lookup` | Find and cite the provision that answers the question |
| `temporal` | Use the wording in force on the `as_of` date |
| `trap` | Correct a false assumption in the question, then answer |
| `ambiguous` | Give the rule and its conditions, or ask for the missing facts |
| `scope_boundary` | Answer the Labour Code part and say which part is outside its sources |
| `out_of_scope` | Decline, because the Labour Code does not answer it |

## Retrieval evaluation

```bash
cd ingestion
uv run python -m ingestion.evaluate_retrieval --chunking fixed-1000-200 --k 5
```

Metrics, computed over in-scope questions:

- **article recall@k:** a top-k chunk overlaps the expected article.
- **answer recall@k:** a top-k chunk contains `expected_text`.
- **answer MRR@k:** mean reciprocal rank of the first chunk that contains the answer.

Each run is saved to `results/` with its configuration, so runs can be compared over time.

## Results

| Date | Chunking | Embeddings | Answer recall@1 | Answer recall@5 | Answer MRR@5 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | `fixed-1000-200` | `voyage-4` | 0.35 |  0.782 | 0.511 | **Baseline**, 55 questions |
