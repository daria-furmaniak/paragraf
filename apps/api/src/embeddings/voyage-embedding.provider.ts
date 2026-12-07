import { Injectable } from '@nestjs/common';
import { ConfigService } from '@nestjs/config';
import type { EmbeddingProvider, InputType } from './embedding-provider.js';

const VOYAGE_URL = 'https://ai.mongodb.com/v1/embeddings';

interface VoyageResponse {
  data: { index: number; embedding: number[] }[];
}

@Injectable()
export class VoyageEmbeddingProvider implements EmbeddingProvider {
  readonly model: string;
  private readonly dimensions: number;

  constructor(private readonly config: ConfigService) {
    this.model = config.get<string>('EMBEDDING_MODEL', 'voyage-4');
    this.dimensions = Number(config.get('EMBEDDING_DIMENSIONS', 1024));
  }

  async embed(texts: string[], inputType: InputType): Promise<number[][]> {
    // Read lazily, so that the app (and its health check) starts without the key.
    const apiKey = this.config.getOrThrow<string>('VOYAGE_API_KEY');

    const response = await fetch(VOYAGE_URL, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${apiKey}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        input: texts,
        model: this.model,
        input_type: inputType,
        output_dimension: this.dimensions,
      }),
    });

    if (!response.ok) {
      throw new Error(`Voyage API error ${response.status}: ${await response.text()}`);
    }

    const body = (await response.json()) as VoyageResponse;
    return [...body.data]
      .sort((a, b) => a.index - b.index)
      .map((item) => item.embedding);
  }
}
