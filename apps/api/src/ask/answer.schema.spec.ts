import { modelAnswerSchema } from './answer.schema.js';

describe('modelAnswerSchema', () => {
  it('accepts a refusal without the citations field', () => {
    const parsed = modelAnswerSchema.parse({
      status: 'refused',
      answer: 'To pytanie wykracza poza Kodeks pracy.',
    });

    expect(parsed.citations).toEqual([]);
  });

  it('rejects an unknown status', () => {
    expect(() =>
      modelAnswerSchema.parse({ status: 'maybe', answer: 'x', citations: [] }),
    ).toThrow();
  });
});
