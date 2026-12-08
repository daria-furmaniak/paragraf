import { Inject, Injectable } from '@nestjs/common';
import {
  ANSWER_GENERATOR,
  type AnswerGenerator,
} from '../llm/answer-generator.js';
import {
  RetrievalService,
  type RetrievedChunk,
} from '../retrieval/retrieval.service.js';
import type { ModelAnswer } from './answer.schema.js';
import { buildUserMessage, SYSTEM_PROMPT } from './prompt.js';

export interface AskResult {
  status: ModelAnswer['status'];
  answer: string;
  citations: { source: number; article: string; pageStart: number | null; pageEnd: number | null }[];
  sources: (Omit<RetrievedChunk, 'id'> & { source: number })[];
  asOf: string;
  model: string | null;
  usage: { inputTokens: number; outputTokens: number };
  timingsMs: { retrieval: number; generation: number; total: number };
}

const NO_SOURCES_ANSWER =
  'Nie znalazłem w dostępnych przepisach fragmentów, które odpowiadają na to pytanie.';

@Injectable()
export class AskService {
  constructor(
    private readonly retrieval: RetrievalService,
    @Inject(ANSWER_GENERATOR) private readonly generator: AnswerGenerator,
  ) {}

  async ask(question: string, asOf: string): Promise<AskResult> {
    const started = performance.now();
    const chunks = await this.retrieval.search(question, asOf);
    const retrieved = performance.now();

    const sources = chunks.map(({ id: _id, ...chunk }, i) => ({ source: i + 1, ...chunk }));

    if (chunks.length === 0) {
      return {
        status: 'refused',
        answer: NO_SOURCES_ANSWER,
        citations: [],
        sources,
        asOf,
        model: null,
        usage: { inputTokens: 0, outputTokens: 0 },
        timingsMs: { retrieval: ms(started, retrieved), generation: 0, total: ms(started, retrieved) },
      };
    }

    const generated = await this.generator.generate(
      SYSTEM_PROMPT,
      buildUserMessage(question, asOf, chunks),
    );
    const finished = performance.now();

    // Keep only citations that point at a source the model was actually given.
    const citations = generated.answer.citations
      .filter((citation) => citation.source <= chunks.length)
      .map((citation) => {
        const chunk = chunks[citation.source - 1];
        return { ...citation, pageStart: chunk.pageStart, pageEnd: chunk.pageEnd };
      });

    return {
      status: generated.answer.status,
      answer: generated.answer.answer,
      citations,
      sources,
      asOf,
      model: generated.model,
      usage: generated.usage,
      timingsMs: {
        retrieval: ms(started, retrieved),
        generation: ms(retrieved, finished),
        total: ms(started, finished),
      },
    };
  }
}

function ms(from: number, to: number): number {
  return Math.round(to - from);
}
