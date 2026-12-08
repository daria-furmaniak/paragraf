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

## Answer evaluation

Runs the whole dataset through the API (`POST /ask`) and checks what can be checked without a judge. Start the API first (`pnpm dev`), then:

```bash
cd ingestion
uv run python -m ingestion.evaluate_answers --label haiku
```

- **status accuracy:** the agent refuses out-of-scope questions and does not refuse in-scope ones (an honest `partial` counts as correct for an in-scope question).
- **refusal recall:** share of out-of-scope questions that were refused.
- **citation hit rate:** an expected article is among the cited ones.
- **forbidden content:** answers that contain a `must_not_include` fragment (e.g. an outdated wording).

Use `--ids kp-t01 kp-t04` to check single questions without saving a result.

## Results

| Date | Chunking | Embeddings | Answer recall@1 | Answer recall@5 | Answer MRR@5 | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-12-07 | `fixed-1000-200` | `voyage-4` | 0.35 |  0.8 | 0.555 | **Baseline**, 55 questions |
| 2026-12-08 | `structure-v1` | `voyage-4` | 0.51 | 0.64 | 0.555 | Paragraph chunks with context and date filter (ADR-003); recall@10 0.73 vs 0.89 |
| 2026-12-08 | `structure-v1` + article expansion | `voyage-4` | 0.56 | 0.69 | 0.614 | Small-to-big: search paragraphs, return whole articles (k = 5 articles); recall@10 0.855 |

### Answers

| Date | Retrieval | Model | Status accuracy | Full answers | Citation hit rate | False refusals | Tokens in / out per question | Latency p50 / p95 | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-08 | `fixed-1000-200`, top 5 | `claude-haiku-5-5` | 0.98 | 0.48 (27 of 56) | 0.86 | 1 | 3,960 / 640 | 3.5 s / 5.0 s | **Baseline**, 62 questions |
| 2026-12-08 | `structure-v1`, top 5 | `claude-haiku-5-5` | 0.97 | 0.46 (26 of 56) | 0.76 | 1 | 2,490 / 580 | 3.1 s / 4.7 s | Temporal questions now correct (`kp-t04`); fewer colloquial answers |
| 2026-12-08 | `structure-v1` + article expansion, top 5 | `claude-haiku-5-5` | 0.97 | 0.48 (27 of 56) | 0.745 | 2 | 4,490 / 645 | 3.5 s / 5.1 s | Model dropped article suffixes (148[1] → 148) in 4 answers |
| 2026-12-08 | same + `article` attribute on sources | `claude-haiku-5-5` | 0.97 | 0.50 (28 of 56) | 0.78 | 2 | 4,580 / 675 | 3.4 s / 5.2 s | Suffix errors fixed; not adopted as default (cost +84% vs `structure-v1`) |

These checks do not judge whether an answer is correct. `kp-t04` passes all of them but gives the wrong wording for the date it asks about (see `docs/notes/baseline-observations.md`). An LLM judge comparing answers with `reference_answer` is planned.
