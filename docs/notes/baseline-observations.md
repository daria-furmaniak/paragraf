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

- naive baseline saturates recall@5 on a vocabulary-matched dataset; the dataset needs harder questions.

## Evaluation on 55 questions (2026-12-07)

Dataset: 21 questions using the statute's vocabulary (`kp-*`) and 34 colloquial, scenario-based questions written from the point of view of a small business owner (`jgd-*`, including traps).

| Metric | Value |
| --- | --- |
| Article recall@1 | 0.60 |
| Answer recall@1 | 0.35 |
| Answer recall@5 | 0.78 (43 of 55) |
| Article recall@10 | 0.96 |
| Answer recall@10 | 0.89 |

By group, answer recall@5 is **100% for `kp-*`** (21 of 21) and **65% for `jgd-*`** (22 of 34). The first dataset was too easy: questions that reuse the statute's words are solved by any embedding model. Colloquial questions are where the baseline fails.

### Failure patterns

1. **Vocabulary gap.** `jgd-025` ("I close the shop for two weeks, do employees get paid?") retrieves nothing from art. 81 in the top 10. The statute talks about an employee "ready to work who was prevented by reasons attributable to the employer"; the question never uses those words. `jgd-012` (employer's safety liability, art. 207) only reaches rank 8.
2. **False premises steer retrieval.** `jgd-trap-001` asks whether a person on a civil contract gets annual leave. Retrieval follows the word "leave" and never reaches art. 22 (what counts as an employment relationship), which is the real answer. Answering traps needs the agent to reformulate the question, not just embed it.
3. **Answers that need several articles.** `jgd-016` and `jgd-024` (deducting damage from pay) retrieve the liability articles but not art. 91 § 1 (no deduction without written consent). A single top-k search rarely covers two distant articles.
4. **Right article, wrong part.** `jgd-028` ranks a chunk of art. 177 first, but no retrieved chunk contains the protection rule itself: art. 177 is long, and fixed-size chunks split it. `jgd-003` (art. 94) shows the same at rank 3 vs 8.
5. **Low precision at rank 1.** Only 35% of questions have the answer in the first chunk.

### What each failure suggests

| Pattern | Candidate fix | Stage |
| --- | --- | --- |
| Right article, wrong part | Structure-aware chunking (article / paragraph) | 2 |
| Vocabulary gap | Hybrid search, contextual chunk headers, query rewriting | 2 |
| Low precision at rank 1 | Re-ranking | 2 |
| False premises, several articles | Agent that plans and runs several searches | 3 |

## First end-to-end answers from `/ask` (2026-12-08)

Setup: retrieval as above (top 5), `claude-haiku-5-5`, structured output with status and citations. About 3,900 input and 500–1,000 output tokens per question; 3.3–4.7 s in total, of which retrieval takes about 0.4 s.

| Question | Status | Verdict |
| --- | --- | --- |
| `jgd-trap-001` (civil contract, no annual leave?) | partial | Honest but not useful. It doubted the false premise and did not invent anything, but art. 22 was not retrieved, so it could not say that this is an employment relationship. |
| `oos-005` (social security contributions) | refused | Correct: no amounts from memory. But it cited 4 unrelated sources and described them at length. Prompt fixed: a refusal has no citations and one or two sentences. |
| `kp-t01` (mobbing definition today) | answered | Mostly correct: presents the new definition as the current one. Then says it cannot tell which wording is in force, because the entry-into-force date (2026-11-05, footnote 6) was not in any retrieved chunk. |
| `kp-t04` (mobbing definition on 2026-10-15) | answered | **Wrong.** It presents the new definition as the one in force on 15 October, then contradicts itself in a caveat. The old wording applied on that date. |

### Findings

1. **Temporal questions cannot be solved by prompting.** Both wordings of art. 94[3] were retrieved, and the prompt tells the model to prefer the wording in force on the "as of" date. But the date that decides it sits in a footnote far from the article, so the model guessed. The fix belongs in the data: each chunk needs `valid_from` / `valid_to`, and retrieval must filter by the question's date (stage 2).
2. **The model is honest when sources are missing.** In the trap and out-of-scope questions it did not fill gaps with its own knowledge. Completeness has to come from better retrieval, not from relaxing the "sources only" rule.
3. **Retrieval for in-scope topics looks strong** (similarity 0.64–0.75 for mobbing), while the out-of-scope question scored 0.41–0.46. A similarity threshold for an early refusal may be possible; it needs the distribution over the whole dataset before choosing a value.
4. **Overlapping chunks repeat content.** For mobbing, 3 of 5 sources contain the same paragraph, which wastes context. Structure-aware chunking should remove most of this.

## Answer evaluation baseline (2026-12-08)

All 62 questions through `/ask` with `claude-haiku-5-5` (results: `evals/results/2026-12-08_answers_haiku.json`).

| Metric | Value |
| --- | --- |
| Status accuracy | 0.98 (one false refusal) |
| Refusal recall (out of scope) | 1.00 |
| Full answers (in scope) | 0.48: 20 of 21 `kp-*`, 6 of 34 `jgd-*` |
| Citation hit rate | 0.86 |
| Tokens per question | about 3,960 in, 640 out |
| Latency | p50 3.5 s, p95 5.0 s |

### Findings

1. **Partial answers measure retrieval gaps.** The model answers in full almost every question that uses the statute's words, but only 6 of 34 colloquial questions. In the rest it says honestly that the sources are not enough. Better retrieval should turn these into full answers.
2. **Refusals are reliable.** All out-of-scope questions were refused, with no amounts or rules from memory. The only false refusal (`jgd-trap-001`) is a retrieval miss: art. 22 was never retrieved.
3. **Temporal answers are still wrong in a way the checks miss.** `kp-t04` (mobbing on 2026-10-15) gives the new wording, which was not yet in force; it passes status, citation and forbidden-content checks. `kp-t01` is flagged for "długotrwał", although it mentions the old wording only as the earlier version. Keyword checks are too blunt for these cases; they need date-aware retrieval (stage 2) and an LLM judge.
4. **Right content, wrong article number.** `kp-t03` quotes the correct rule but attributes it to art. 18[3e] instead of 18[3d]: the chunk did not include the article heading. Structure-aware chunking should fix this.
5. **Results vary between runs.** Two runs on the same day differed for a few questions (e.g. `kp-t04` was `partial` in the first run, and two answers had no citation list). Comparisons should use several runs or focus on large differences.
6. **The evaluation itself needed fixes.** Superscript article numbers ("art. 94³") were first scored as misses, and an omitted `citations` field and answers cut off at 1,024 output tokens caused API errors. Each was caught by the evaluation and fixed in code or schema.

## Experiment: structure-aware chunks `structure-v1` (2026-12-08)

Paragraph-level chunks with a context heading and validity dates (ADR-003), filtered by the question's date. Same dataset, embeddings and model as the baselines.

| Metric | `fixed-1000-200` | `structure-v1` |
| --- | --- | --- |
| Answer recall@1 | 0.35 | **0.51** |
| Answer recall@5 | **0.80** | 0.64 |
| Answer recall@10 | **0.89** | 0.73 |
| Answer MRR@5 | 0.555 | 0.555 |
| Full answers from `/ask` | 0.48 | 0.46 |
| Citation hit rate | 0.86 | 0.76 |
| Input tokens per question | 3,960 | **2,490** |

### What improved

- **Questions in the statute's words are solved at rank 1.** All 21 `kp-*` questions have the answer in the top 2, 18 of them at rank 1.
- **Temporal questions are correct.** `kp-t04` (mobbing on 2026-10-15) now gets only the old wording and answers with it; `kp-t03` cites the right article (18[3d]). No answer contains forbidden content. The date filter solved what prompting could not.
- **Input tokens dropped by 37%**, because five paragraphs are shorter than five 1,000-character windows.

### What got worse

- **Coverage for colloquial questions dropped.** Several `jgd-*` questions that the baseline answered in the top 5 now miss entirely (e.g. `jgd-001`, `jgd-012`, `jgd-016`, `jgd-024`). Checked: every `expected_text` is contained in some unit, so this is a retrieval effect, not a measurement error.
- **Likely cause:** a 1,000-character window covers several neighbouring paragraphs, so a vaguely worded question has more text to match. A single paragraph is precise but narrow, and five of them carry less context in total.

### Next experiments

1. **Small-to-big retrieval:** search paragraphs, but give the model the whole article for each hit. Keeps the precision of small chunks and restores context.
2. **Hybrid search:** full-text search alongside vectors, for questions whose key words do appear in the statute.
3. **Query rewriting:** turn colloquial questions into the statute's vocabulary before searching (the remaining misses such as art. 81 and art. 22).

## Experiment: small-to-big retrieval (2026-12-08)

Search still runs over `structure-v1` paragraphs (with the date filter), but the 50 best paragraphs are grouped by article, articles are ranked by their best paragraph, and each of the top 5 is passed to the model as one source assembled from all of its paragraphs in force. Articles over 6,000 characters (4 of 423, e.g. art. 29 and 183) keep only the paragraphs that were hits, with `[…]` for the gaps. Enabled with `RETRIEVAL_EXPAND=article`; evaluated with `evaluate_retrieval --expand article`.

| Metric | Baseline | `structure-v1` | + article expansion |
| --- | --- | --- | --- |
| Answer recall@1 | 0.35 | 0.51 | **0.56** |
| Answer recall@5 | **0.80** | 0.64 | 0.69 |
| Answer recall@10 | **0.89** | 0.73 | 0.855 |
| Answer MRR@5 | 0.555 | 0.555 | **0.614** |
| Full answers from `/ask` | 0.48 | 0.46 | 0.50 |
| Citation hit rate | **0.86** | 0.76 | 0.78 |
| Input tokens per question | 3,960 | **2,490** | 4,580 |

### Findings

- **Retrieval improved on every metric** compared with `structure-v1`, and recall@10 is close to the baseline again. Most colloquial questions are back in the top 10.
- **Answers did not improve.** One more full answer (28 vs 26 of 56) is within noise, while input tokens grew by 84%.
- **A citation bug surfaced.** In the first run the model cited art. 148 instead of art. 148[1] in 4 answers (`kp-016`, `jgd-005`, `jgd-021`, `jgd-026`; 1 in `structure-v1`, 0 in the baseline). With paragraph sources the full number repeated in every context line; in an assembled article it appears once, followed by bare `§ 2.` lines, and the model rebuilt the number without the suffix. Fix: `<source … article="148[1]">` plus a prompt rule that the bracketed number is part of the article number. Citation hit rate went from 0.745 to 0.78 and the suffix errors disappeared. The fix applies to every structure-aware source, not only to this mode.
- **The remaining misses are a vocabulary gap.** `jgd-001`, `jgd-024`, `jgd-025`, `jgd-027` and `jgd-trap-001` are not in the top 10 with any strategy: the colloquial question is not semantically close to any paragraph. More context cannot fix that.

### Decision

Keep the code, but default to `RETRIEVAL_EXPAND=none`: better ranking that does not turn into better answers is not worth 84% more input tokens. Revisit when the answer judge (LLM vs `reference_answer`) can show whether whole articles make answers more complete in ways the current metrics miss.

### Next experiments

1. **Query rewriting** into the statute's vocabulary, aimed at the vocabulary-gap misses above.
2. **Hybrid search** (full-text + vectors), including the missing-space dictionary fix.
3. Re-run `structure-v1` answers with the `article` attribute to measure the citation fix on its own.
