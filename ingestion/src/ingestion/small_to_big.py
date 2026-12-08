"""Small-to-big retrieval: search over paragraphs, give the model whole articles.

The same assembly runs in the API (apps/api/src/retrieval/assemble-article.ts); keep them in sync.
"""

import re

# Last segment of a unit's context line: "… › Art. 29 § 3[1]" -> article heading + paragraph label.
HEADER = re.compile(r"^(.*Art\. \S+?)(?: § (\S+))?$")
GAP = "[…]"


def assemble_article(chunks: list[tuple[str, bool]], max_chars: int) -> str:
    """Join the chunks of one article (in document order) into a single source.

    `chunks` holds (content, is_hit) pairs, where content is "<context line>\\n<text>" and
    is_hit marks chunks that the vector search returned. Articles longer than `max_chars`
    keep only the hit chunks, with "[…]" where text was left out.
    """
    total = sum(len(content) for content, _ in chunks)
    keep = [True] * len(chunks) if total <= max_chars else [hit for _, hit in chunks]

    heading = None
    lines: list[str] = []
    previous_label = None
    skipped = False
    for (content, _), kept in zip(chunks, keep, strict=True):
        header, _, text = content.partition("\n")
        match = HEADER.match(header)
        article_heading, label = (match.group(1), match.group(2)) if match else (header, None)
        heading = heading or article_heading
        if not kept:
            skipped = True
            continue
        if skipped:
            lines.append(GAP)
        skipped = False
        # Long paragraphs are split into parts; label only the first part.
        prefix = f"§ {label}. " if label and label != previous_label else ""
        previous_label = label
        lines.append(prefix + text)
    if skipped:
        lines.append(GAP)
    return "\n".join([heading or "", *lines])
