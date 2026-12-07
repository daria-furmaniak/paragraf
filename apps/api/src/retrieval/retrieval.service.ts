import { Inject, Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import { DbService } from '../db/db.service.js';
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
}

interface ChunkRow {
  id: string;
  act_id: string;
  chunk_index: number;
  content: string;
  page_start: number | null;
  page_end: number | null;
  similarity: number;
}

@Injectable()
export class RetrievalService {
  private readonly chunking: string;
  private readonly topK: number;

  constructor(
    private readonly db: DbService,
    @Inject(EMBEDDING_PROVIDER) private readonly embeddings: EmbeddingProvider,
    config: ConfigService,
  ) {
    this.chunking = config.get<string>('RETRIEVAL_CHUNKING', 'fixed-1000-200');
    this.topK = Number(config.get('RETRIEVAL_TOP_K', 5));
  }

  async search(question: string): Promise<RetrievedChunk[]> {
    const [vector] = await this.embeddings.embed([question], 'query');
    const { rows } = await this.db.pool.query<ChunkRow>(
      `SELECT id, act_id, chunk_index, content, page_start, page_end,
              1 - (embedding <=> $1::vector) AS similarity
         FROM chunks
        WHERE chunking = $2 AND embedding_model = $3
        ORDER BY embedding <=> $1::vector
        LIMIT $4`,
      [`[${vector.join(',')}]`, this.chunking, this.embeddings.model, this.topK],
    );

    return rows.map((row) => ({
      id: Number(row.id),
      actId: row.act_id,
      chunkIndex: row.chunk_index,
      content: row.content,
      pageStart: row.page_start,
      pageEnd: row.page_end,
      similarity: Number(row.similarity),
    }));
  }
}
