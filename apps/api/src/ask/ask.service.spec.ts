import type { AnswerGenerator, GeneratedAnswer } from '../llm/answer-generator.js';
import type { RetrievalService, RetrievedChunk } from '../retrieval/retrieval.service.js';
import { AskService } from './ask.service.js';

const chunks: RetrievedChunk[] = [
  { id: 10, actId: 'kodeks-pracy', chunkIndex: 103, content: 'Art. 36…', pageStart: 21, pageEnd: 21, similarity: 0.6 },
  { id: 11, actId: 'kodeks-pracy', chunkIndex: 104, content: '3) 3 miesiące…', pageStart: 21, pageEnd: 22, similarity: 0.5 },
];

const generated: GeneratedAnswer = {
  answer: {
    status: 'answered',
    answer: 'Okres wypowiedzenia wynosi 3 miesiące [2].',
    citations: [
      { source: 2, article: 'art. 36 § 1 pkt 3' },
      { source: 7, article: 'art. 999' },
    ],
  },
  model: 'claude-test',
  usage: { inputTokens: 1200, outputTokens: 80 },
};

function setup(found: RetrievedChunk[]) {
  const search = vi.fn().mockResolvedValue(found);
  const retrieval = { search };
  const generate = vi.fn().mockResolvedValue(generated);
  const generator: AnswerGenerator = { generate };
  const service = new AskService(retrieval as unknown as RetrievalService, generator);
  return { service, generate, search };
}

describe('AskService', () => {
  it('answers with citations mapped to the retrieved sources', async () => {
    const { service } = setup(chunks);

    const result = await service.ask('Ile wynosi okres wypowiedzenia po 4 latach?', '2026-12-07');

    expect(result.status).toBe('answered');
    expect(result.citations).toEqual([
      { source: 2, article: 'art. 36 § 1 pkt 3', pageStart: 21, pageEnd: 22 },
    ]);
    expect(result.sources.map((s) => s.source)).toEqual([1, 2]);
    expect(result.usage).toEqual({ inputTokens: 1200, outputTokens: 80 });
  });

  it('searches only wordings in force on the question date', async () => {
    const { service, search } = setup(chunks);

    await service.ask('Jak definiowano mobbing?', '2026-10-15');

    expect(search).toHaveBeenCalledWith('Jak definiowano mobbing?', '2026-10-15');
  });

  it('drops citations that point at sources the model was not given', async () => {
    const { service } = setup(chunks);

    const result = await service.ask('pytanie', '2026-12-07');

    expect(result.citations.some((c) => c.source === 7)).toBe(false);
  });

  it('refuses without calling the model when nothing was retrieved', async () => {
    const { service, generate } = setup([]);

    const result = await service.ask('pytanie', '2026-12-07');

    expect(result.status).toBe('refused');
    expect(generate).not.toHaveBeenCalled();
  });
});
