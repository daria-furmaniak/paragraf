import { z } from 'zod';

export const ANSWER_STATUSES = ['answered', 'partial', 'refused'] as const;

/** What the model must return, validated after every call. */
export const modelAnswerSchema = z.object({
  status: z.enum(ANSWER_STATUSES),
  answer: z.string().min(1),
  // The model sometimes omits the field when it has nothing to cite (e.g. a refusal).
  citations: z
    .array(
      z.object({
        source: z.number().int().positive(),
        article: z.string().min(1),
      }),
    )
    .default([]),
});

export type ModelAnswer = z.infer<typeof modelAnswerSchema>;

/** The same shape as a JSON Schema, for the tool definition sent to the model. */
export const answerToolInputSchema = {
  type: 'object' as const,
  properties: {
    status: {
      type: 'string',
      enum: [...ANSWER_STATUSES],
      description:
        'answered: the sources fully answer the question; partial: only part of it; refused: the sources do not answer it.',
    },
    answer: {
      type: 'string',
      description: 'The answer in Polish, in plain language, with source numbers like [1].',
    },
    citations: {
      type: 'array',
      description: 'Every source the answer relies on.',
      items: {
        type: 'object',
        properties: {
          source: { type: 'integer', description: 'The source number, e.g. 1.' },
          article: {
            type: 'string',
            description: 'The cited provision as written in the source, e.g. "art. 36 § 1 pkt 3".',
          },
        },
        required: ['source', 'article'],
      },
    },
  },
  required: ['status', 'answer', 'citations'],
};
