# Baseline retrieval: first observations

Manual check of the stage 1 baseline before the formal evaluation.

- **Setup:** chunking `fixed-1000-200` (1,000-character windows, 200-character overlap, raw extracted text), embeddings `voyage-4` (1024 dimensions), cosine distance in pgvector, top 5 results.
- **Index:** Labour Code, 478 chunks, PDF pages 1–97.
- **Date:** 2026-12-07.

## Query 1: notice period

**Question:** "Ile wynosi okres wypowiedzenia po 4 latach pracy?"
**Expected:** art. 36 § 1 pkt 3 ("3 miesiące, jeżeli pracownik był zatrudniony co najmniej 3 lata").

| Rank | Chunk | Page | Similarity | Content |
| --- | --- | --- | --- | --- |
| 1 | 107 | 22 | 0.614 | Art. 38: consulting a notice with the trade union |
| 2 | 103 | 21 | 0.594 | End of art. 34, then the start of **art. 36 § 1**, cut off mid-sentence |
| 3 | 106 | 22 | 0.576 | Paid time off to look for a new job after notice |
| 4 | 102 | 21 | 0.570 | Stating the reason for terminating a contract |
| 5 | 109 | 22 | 0.568 | Contract ending when the notice period expires |

### What works

- All 5 results come from the right part of the code (pages 21–22, termination of employment contracts). The model matches the topic even though the question is worded very differently from the statute.
- The chunk where art. 36 starts is ranked 2nd, so this question counts as a hit for article recall@5.
- No noise in the results: no announcement preamble, no EU directive footnote, no page headers.

### Weaknesses of naive chunking

1. **Articles are split across chunks.** Chunk 103 starts with the end of art. 34 and stops at "Okres wypowiedzenia umowy o pracę zawart…". The actual answer (the list of notice periods) is almost certainly in chunk 104, which is **not** in the top 5. An LLM would see the article heading without its content.
2. **A related but wrong article ranks first.** Art. 38 (trade union consultation) is about notices, but it does not answer the question.
3. **Similarity scores are close together** (0.614 to 0.568). The model barely separates the relevant chunk from its neighbours. Re-ranking may help.
4. **Hyphenated words remain** ("roz- wiązuje", "wypowiedze- nia"). They do not hurt embeddings much here, but they will break full-text search in stage 2.

## Implications for the evaluation

A "hit" needs a precise definition. The evaluation will report two metrics:

- **Article recall@5:** a top-5 chunk contains the start of the expected article or lies within its span.
- **Answer recall@5:** a top-5 chunk contains the text that actually answers the question. Each dataset item gets an `expected_text` field for this.

For query 1, the first metric is a hit and the second is most likely a miss. The gap between the two numbers is the main argument for structure-aware chunking in stage 2.
