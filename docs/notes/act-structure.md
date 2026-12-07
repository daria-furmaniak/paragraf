# Labour Code: structure of the source text

Observations from comparing `data/raw/kodeks-pracy/text.pdf` with the extracted `text.txt` (pdfplumber). They are the input for ADR-002 (parsing and chunking).

- **Source:** consolidated text of the Labour Code, Dz.U. 2026 poz. 1245, announced on 2026-09-01.
- **Law as of:** 2026-08-27. This is the date stated in the announcement itself, not the announcement date.
- **Size:** 97 PDF pages, about 400,000 characters of extracted text.

## Document layout

1. **Announcement, pages 1–3.** The Marshal's announcement lists the amending acts it includes. It also quotes provisions that are **not** part of the consolidated text, e.g. transitional articles of the amending acts. These quoted articles start with `Art. 5.`, `Art. 6.` and so on, exactly like real articles (9 such lines). **The parser must skip everything before the attachment**, or these articles will be indexed as Labour Code articles.
2. **Attachment, from page 4.** It starts at the line `Załącznik do obwieszczenia…`, followed by `USTAWA z dnia 26 czerwca 1974 r. Kodeks pracy`.
3. **Footnote 1** lists the implemented EU directives. It spans several pages.
4. **Body:** `Preambuła (uchylona)`, then the articles grouped into units.

## Hierarchy

| Level | Example | Count in text |
| --- | --- | --- |
| Part (*dział*) | `DZIAŁ PIERWSZY` | 16 |
| Chapter (*rozdział*) | `Rozdział I`, `Rozdział IIa` | 60 |
| Article | `Art. 36.`, `Art. 67[18].` | 487 |
| Paragraph | `§ 1.`, `§ 1[1].` | about 980 |
| Point | `1)`, `2)` | many |
| Letter | `a)` | 57 lines |
| Indent (*tiret*) | `– …` | 26 lines |

Not every article has paragraphs. Points can sit directly under an article (e.g. art. 154 § 1 lists points, art. 2 has none).

## Problems for the parser

### Superscript article numbers

Inserted articles have superscript numbers. In the attachment, the extraction renders them in brackets: `Art. 3[1].`, `Art. 67[18].`, `§ 1[1].`, `art. 94[3a]` (530 occurrences). The same appears in cross-references (`art. 18[1] i 18[2]`).

In the announcement part, the superscript is lost: `art. 3021` means art. 302¹. This is another reason to skip the announcement.

**Decision for the parser:** keep a canonical article id such as `67^18` and a display form `art. 67¹⁸`, so that both citations and user questions ("art. 67 18", "67¹⁸") can be matched.

### Repealed units

60 articles are only `Art. X. (uchylony)`, and repealed paragraphs and points look the same (`§ 5. (uchylony)`). They carry no content. Index them as metadata, not as chunks, so the agent can say "this article was repealed".

### Page headers

Every page from page 2 on starts with `Dziennik Ustaw – N – Poz. 1245` (96 lines). They often fall in the middle of an article and must be removed before parsing.

### Footnotes mixed into the text

The extraction places footnote text at the bottom of each page, i.e. **in the middle of the article flow** (e.g. the directive list continues right after `Art. 3[1]` on page 5). About 50 footnotes (`2) Zdanie drugie w brzmieniu ustalonym przez…`) look like numbered points (`2) …`). Footnote reference marks stick to the text: `(Dz. U. poz. 1661).3)`, `§ 5. (uchylony)4)`.

Ideas to separate them: footnotes use a smaller font in the PDF, so pdfplumber's character size (`chars[].size`) can tell them apart from body text. Positional cropping (the footnote area at the page bottom) is a fallback.

### Two versions of the same provision

Some provisions appear **twice**: the wording in force on the "law as of" date and a future wording. Example: art. 18³ᵃ § 2 is printed as `§ 2.5)` and then `§ 2.6)`. Footnote 5 says the first version applies until the change from footnote 6, and footnote 6 says the new wording enters into force on **2026-11-05**, i.e. it is already in force today. At least 5 such pairs exist (footnotes 5/6, 8/9, 11/12, 25/26, 28/29).

**Consequence:** without handling this, the agent could quote outdated law. Each chunk needs `valid_from` / `valid_to` metadata, and retrieval must filter by the date of the question (default: today). This is a strong topic for ADR-002 and for evaluation cases.

### Hyphenation

636 lines end with a hyphenated word (`okreś-` / `lony`, `praco-` / `dawca`). Words must be re-joined before chunking and before full-text indexing, or both search methods will miss them. Watch out for real hyphens: `Kodeks pracy – …` uses an en dash, and compound words keep their hyphen.

## Cross-references

Articles refer to each other in forms like `art. 36 § 1 pkt 3`, `§ 1`, `przepis § 1`, `art. 18[1] i 18[2]`. A first version of `follow_reference` can use a regex over these forms. Relative references (`§ 1` inside the same article) must be resolved against the current article.

## Checks to automate

- Article numbers are strictly increasing in the attachment (catches lost footnote or header lines).
- Known articles parse correctly: art. 36 § 1 (notice periods: 2 weeks / 1 month / 3 months), art. 154 § 1 (leave: 20 / 26 days), art. 67[18] (remote work).
- No chunk contains `Dziennik Ustaw –` or a footnote line.
