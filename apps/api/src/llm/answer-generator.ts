import type { ModelAnswer } from '../ask/answer.schema.js';

export interface GeneratedAnswer {
  answer: ModelAnswer;
  model: string;
  usage: { inputTokens: number; outputTokens: number };
}

export interface AnswerGenerator {
  generate(system: string, userMessage: string): Promise<GeneratedAnswer>;
}

export const ANSWER_GENERATOR = Symbol('ANSWER_GENERATOR');
