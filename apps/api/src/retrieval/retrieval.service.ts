import { Inject, Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { DbService } from '../db/db.service.js';
import { assembleArticle } from './assemble-article.js';
import {
  EMBEDDING_PROVIDER,
  type EmbeddingProvider,
} from '../embeddings/embedding-provider.js';

export interface RetrievedChunk {
  id: number;
  actId: string;
  chunkIndex: number;
  content: string;
  pageStart: number | null;
  pageEnd: number | null;
  similarity: number;
  /** Set for structure-aware chunks (ADR-003), null for fixed-size ones. */
  article?: string | null;
  paragraph?: string | null;
}

interface ChunkRow {
  id: string;
  act_id: string;
  chunk_index: number;
  content: string;
  page_start: number | null;
  page_end: number | null;
  similarity: number;
  article: string | null;
  paragraph: string | null;
}

interface ArticleChunkRow extends ChunkRow {
  is_hit: boolean;
}

export type RetrievalExpand = 'none' | 'article';

/** Paragraph hits considered before grouping them into articles (small-to-big). */
const CANDIDATES = 50;

/** Chunks of one strategy whose wording is in force on `asOf` (fixed-size chunks have no dates). */
function inForce(alias = ''): string {
  const c = alias ? `${alias}.` : '';
  return `${c}chunking = $2 AND ${c}embedding_model = $3
          AND (${c}valid_from IS NULL OR ${c}valid_from <= $5::date)
          AND (${c}valid_to IS NULL OR ${c}valid_to > $5::date)`;
}

@Injectable()
export class RetrievalService {
  private readonly chunking: string;
  private readonly topK: number;
  private readonly expand: RetrievalExpand;
  private readonly maxArticleChars: number;

  constructor(
    private readonly db: DbService,
    @Inject(EMBEDDING_PROVIDER) private readonly embeddings: EmbeddingProvider,
    config: ConfigService,
  ) {
    this.chunking = config.get<string>('RETRIEVAL_CHUNKING', 'fixed-1000-200');
    this.topK = Number(config.get('RETRIEVAL_TOP_K', 5));
    const expand = config.get<string>('RETRIEVAL_EXPAND', 'none');
    if (expand !== 'none' && expand !== 'article') {
      throw new Error(`RETRIEVAL_EXPAND must be "none" or "article", got "${expand}"`);
    }
    this.expand = expand;
    this.maxArticleChars = Number(config.get('RETRIEVAL_ARTICLE_MAX_CHARS', 6000));
    if (this.expand === 'article' && !this.chunking.startsWith('structure')) {
      throw new Error('RETRIEVAL_EXPAND=article needs structure-aware chunks (e.g. structure-v1)');
    }
  }

  /** Finds the chunks closest to the question among wordings in force on `asOf` (YYYY-MM-DD). */
  async search(question: string, asOf: string): Promise<RetrievedChunk[]> {
    const [vector] = await this.embeddings.embed([question], 'query');
    const params = [`[${vector.join(',')}]`, this.chunking, this.embeddings.model, this.topK, asOf];
    return this.expand === 'article'
      ? this.searchArticles(params)
      : this.searchChunks(params);
  }

  private async searchChunks(params: unknown[]): Promise<RetrievedChunk[]> {
    const { rows } = await this.db.pool.query<ChunkRow>(
      `SELECT id, act_id, chunk_index, content, page_start, page_end, article, paragraph,
              1 - (embedding <=> $1::vector) AS similarity
         FROM chunks
        WHERE ${inForce()}
        ORDER BY embedding <=> $1::vector
        LIMIT $4`,
      params,
    );

    return rows.map((row) => ({
      id: Number(row.id),
      actId: row.act_id,
      chunkIndex: row.chunk_index,
      content: row.content,
      pageStart: row.page_start,
      pageEnd: row.page_end,
      similarity: Number(row.similarity),
      article: row.article,
      paragraph: row.paragraph,
    }));
  }

  /**
   * Small-to-big: ranks articles by their best paragraph and returns each of the top-k
   * articles as one source, assembled from all of its chunks in force on `asOf`.
   */
  private async searchArticles(params: unknown[]): Promise<RetrievedChunk[]> {
    const { rows } = await this.db.pool.query<ArticleChunkRow>(
      `WITH hits AS (
         SELECT id, act_id, article, embedding <=> $1::vector AS distance
           FROM chunks
          WHERE ${inForce()}
          ORDER BY distance
          LIMIT ${CANDIDATES}
       ), top_articles AS (
         SELECT act_id, article, MIN(distance) AS distance
           FROM hits
          GROUP BY act_id, article
          ORDER BY MIN(distance)
          LIMIT $4
       )
       SELECT c.id, c.act_id, c.chunk_index, c.content, c.page_start, c.page_end,
              c.article, c.paragraph, 1 - t.distance AS similarity,
              c.id IN (SELECT id FROM hits) AS is_hit
         FROM chunks c
         JOIN top_articles t ON t.act_id = c.act_id AND t.article = c.article
        WHERE ${inForce('c')}
        ORDER BY t.distance, c.act_id, c.article, c.chunk_index`,
      params,
    );

    const groups = new Map<string, ArticleChunkRow[]>();
    for (const row of rows) {
      const key = `${row.act_id}:${row.article}`;
      groups.set(key, [...(groups.get(key) ?? []), row]);
    }

    return [...groups.values()].map((group) => {
      const [first] = group;
      const pages = group.flatMap((row) => [row.page_start, row.page_end]).filter((p) => p !== null);
      return {
        id: Number(first.id),
        actId: first.act_id,
        chunkIndex: first.chunk_index,
        content: assembleArticle(
          group.map((row) => ({ content: row.content, isHit: row.is_hit })),
          this.maxArticleChars,
        ),
        pageStart: pages.length ? Math.min(...pages) : null,
        pageEnd: pages.length ? Math.max(...pages) : null,
        similarity: Number(first.similarity),
        article: first.article,
        paragraph: null,
      };
    });
  }
}
