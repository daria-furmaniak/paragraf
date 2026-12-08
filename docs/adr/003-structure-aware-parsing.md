# ADR-003: Structure-aware parsing and chunking of legal acts

- **Status:** Accepted
- **Date:** 2026-12-08
- **Author:** Daria Furmaniak

## Context

The stage 1 baseline (`docs/notes/baseline-observations.md`) splits the raw extracted text into 1,000-character windows. The evaluation traced most failures to that choice:

- **Articles are split across chunks.** The heading of art. 36 and its list of notice periods ended up in different chunks; art. 177 was cut so that no retrieved chunk contained the protection rule.
- **Wrong article numbers.** A chunk without its article heading led the model to attribute art. 18[3d] to art. 18[3e].
- **Two wordings of one provision.** Art. 94[3] (mobbing) exists in an old and a new wording. The entry-into-force date (2026-11-05) is only in a footnote far from the article, so the model guessed which wording applied, and was wrong for a question about 15 October 2026.
- **Noise.** Page headers, footnotes and the announcement preamble are mixed into the text; 636 words are hyphenated across lines.

An inspection of the PDF (Dz.U. 2026 poz. 1245) shows that the layout separates these elements reliably:

| Element | Font size | Position |
| --- | --- | --- |
| Body text | 10 pt | Main area |
| Footnotes | 9 pt | Always below the body text on pages 6–97 (no exceptions found) |
| Superscripts: inserted article numbers (`67[18]`) and footnote markers (`28)`) | 6–6.5 pt | Inline |
| Page header `Dziennik Ustaw – N – Poz. 1245` | 10 pt | Top of every page (y ≈ 50) |

Versioned provisions come in footnote pairs. The old wording carries "W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku N"; the new wording points to the amending act, possibly through other footnotes ("ustawy, o której mowa w odnośniku 6"), until a footnote states "wejdzie w życie z dniem 5 listopada 2026 r.".

## Decision

### 1. Parse the PDF layout, not the extracted text

Read characters with their font size and position (pdfplumber) and classify them:

- 10 pt in the main area → body text; drop the page header by position and pattern.
- 9 pt → footnotes; parse them into a map `number → text`.
- 6–6.5 pt directly after an article or paragraph number → part of that number (`Art. 67` + `18` → `67[18]`); elsewhere → a footnote marker attached to the current unit.

Skip everything before `USTAWA z dnia 26 czerwca 1974 r. Kodeks pracy` in the attachment. Re-join words hyphenated at line ends.

### 2. Build the act's structure

Parse the body into a tree: part (*dział*) → chapter (*rozdział*) → article → paragraph (§) → point. Article and paragraph numbers keep the source notation (`94[3]`, `§ 1[1]`), the same as in the golden dataset.

### 3. Chunk by structure, with context

- One chunk per paragraph; one per article when it has no paragraphs.
- A paragraph longer than about 1,500 characters is split by points, repeating its opening sentence in each part.
- Every chunk starts with a heading line, e.g. `Kodeks pracy › Dział drugi › Rozdział II › Art. 36 § 1`, so that the embedding and the model both see where the text comes from.
- Repealed units (`(uchylony)`) are kept as records with `repealed = true` but are not embedded or searched.

Metadata per chunk: `act_id`, `article`, `paragraph`, `heading_path`, `page_start`, `page_end`, `footnotes`, `repealed`, `valid_from`, `valid_to`.

### 4. Resolve validity dates from footnotes

- "W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku N" → `valid_to` = entry-into-force date of footnote N (exclusive).
- "W brzmieniu ustalonym przez … ustawy, o której mowa w odnośniku M" → `valid_from` = the date found by following the footnote chain.
- Units without such footnotes are in force as of the consolidated text (`valid_from` and `valid_to` empty).
- If a chain does not end in a date, parsing **fails**. A guessed date is worse than none.

Retrieval then filters chunks by the question's date: `(valid_from IS NULL OR valid_from <= as_of) AND (valid_to IS NULL OR valid_to > as_of)`.

### 5. Keep the output reviewable and tested

- The parser writes `data/processed/<act>/units.jsonl`, committed to the repository, so every change in parsing shows up as a readable diff.
- Indexing stores these chunks under the chunking name `structure-v1`, next to `fixed-1000-200`, so both can be evaluated on the same database.
- Tests check invariants on the real act: article numbers increase; no chunk contains a page header or footnote text; every versioned unit has resolved dates; known articles parse correctly (art. 36 § 1, art. 154 § 1, both wordings of art. 94[3] with 2026-11-05, art. 67[18]).

## Alternatives considered

- **Regular expressions on `text.txt`.** Footnotes are already interleaved with the body and some superscripts are lost in that file. The layout information needed to separate them is gone.
- **An LLM to segment the act.** Not deterministic, costly to rerun on every change and hard to test. Legal text needs exact boundaries and exact numbers.
- **The HTML text from ISAP.** For the Labour Code it contains only the 1974 wording.
- **Keeping fixed-size chunks and adding a date column.** Dates belong to provisions, not to 1,000-character windows that mix several provisions.

## Consequences

- **Positive:** every retrieved chunk is a complete, correctly numbered provision with its context; temporal questions are answered from data instead of the model's guess; the parsed act can be reviewed as a diff.
- **Negative:** the parser depends on the typesetting of Dziennik Ustaw. A different act or a new consolidated text may need adjustments, which the invariant tests should reveal.
- **Follow-up:** a database migration for the new columns; date filtering in the API's retrieval; re-running both evaluations and recording `structure-v1` in the results tables.
