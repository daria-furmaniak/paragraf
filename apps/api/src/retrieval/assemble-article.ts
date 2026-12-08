/**
 * Small-to-big retrieval: the search runs over paragraphs, but the model gets whole articles.
 * Mirrors ingestion/src/ingestion/small_to_big.py, which the retrieval eval uses; keep them in sync.
 */

export interface ArticleChunk {
  /** "<context line>\n<text>", as stored for structure-aware units (ADR-003). */
  content: string;
  /** True when the vector search returned this chunk. */
  isHit: boolean;
}

// Last segment of a context line: "… › Art. 29 § 3[1]" -> article heading + paragraph label.
const HEADER = /^(.*Art\. \S+?)(?: § (\S+))?$/;
const GAP = '[…]';

/**
 * Joins the chunks of one article (in document order) into a single source.
 * Articles longer than `maxChars` keep only the hit chunks, with "[…]" where text was left out.
 */
export function assembleArticle(chunks: ArticleChunk[], maxChars: number): string {
  const total = chunks.reduce((sum, chunk) => sum + chunk.content.length, 0);
  const keep = chunks.map((chunk) => total <= maxChars || chunk.isHit);

  let heading: string | undefined;
  const lines: string[] = [];
  let previousLabel: string | undefined;
  let skipped = false;

  chunks.forEach((chunk, i) => {
    const newline = chunk.content.indexOf('\n');
    const header = newline === -1 ? chunk.content : chunk.content.slice(0, newline);
    const text = newline === -1 ? '' : chunk.content.slice(newline + 1);
    const match = HEADER.exec(header);
    heading ??= match ? match[1] : header;
    const label = match?.[2];

    if (!keep[i]) {
      skipped = true;
      return;
    }
    if (skipped) lines.push(GAP);
    skipped = false;
    // Long paragraphs are split into parts; label only the first part.
    const prefix = label && label !== previousLabel ? `§ ${label}. ` : '';
    previousLabel = label;
    lines.push(prefix + text);
  });
  if (skipped) lines.push(GAP);

  return [heading ?? '', ...lines].join('\n');
}
