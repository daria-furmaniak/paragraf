export type InputType = 'document' | 'query';

export interface EmbeddingProvider {
  readonly model: string;
  embed(texts: string[], inputType: InputType): Promise<number[][]>;
}

export const EMBEDDING_PROVIDER = Symbol('EMBEDDING_PROVIDER');
