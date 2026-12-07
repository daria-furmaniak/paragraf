import { Module } from '@nestjs/common';
import { EMBEDDING_PROVIDER } from '../embeddings/embedding-provider.js';
import { VoyageEmbeddingProvider } from '../embeddings/voyage-embedding.provider.js';
import { ANSWER_GENERATOR } from '../llm/answer-generator.js';
import { ClaudeAnswerGenerator } from '../llm/claude-answer.generator.js';
import { RetrievalService } from '../retrieval/retrieval.service.js';
import { AskController } from './ask.controller.js';
import { AskService } from './ask.service.js';

@Module({
  controllers: [AskController],
  providers: [
    AskService,
    RetrievalService,
    { provide: EMBEDDING_PROVIDER, useClass: VoyageEmbeddingProvider },
    { provide: ANSWER_GENERATOR, useClass: ClaudeAnswerGenerator },
  ],
})
export class AskModule {}
