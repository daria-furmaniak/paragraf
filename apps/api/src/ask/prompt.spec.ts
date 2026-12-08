import type { RetrievedChunk } from '../retrieval/retrieval.service.js';
import { buildUserMessage, formatSources, SYSTEM_PROMPT } from './prompt.js';

const chunk = (overrides: Partial<RetrievedChunk>): RetrievedChunk => ({
  id: 1,
  actId: 'kodeks-pracy',
  chunkIndex: 0,
  content: 'Art. 36. § 1. Okres wypowiedzenia…',
  pageStart: 21,
  pageEnd: 21,
  similarity: 0.6,
  ...overrides,
});

describe('formatSources', () => {
  it('numbers sources from 1 and shows their pages', () => {
    const text = formatSources([chunk({}), chunk({ pageStart: 21, pageEnd: 22 })]);

    expect(text).toContain('<source id="1" act="kodeks-pracy" pages="21">');
    expect(text).toContain('<source id="2" act="kodeks-pracy" pages="21-22">');
  });

  it('names the article of structure-aware sources, keeping its suffix', () => {
    const text = formatSources([chunk({ article: '148[1]' })]);

    expect(text).toContain('<source id="1" act="kodeks-pracy" article="148[1]" pages="21">');
  });
});

describe('buildUserMessage', () => {
  it('contains the sources, the date and the question', () => {
    const message = buildUserMessage('Ile wynosi okres wypowiedzenia?', '2026-12-07', [chunk({})]);

    expect(message).toContain('<sources>');
    expect(message).toContain('As of: 2026-12-07');
    expect(message).toContain('<question>\nIle wynosi okres wypowiedzenia?\n</question>');
  });
});

describe('SYSTEM_PROMPT', () => {
  it('limits the model to the sources and asks it to refuse otherwise', () => {
    expect(SYSTEM_PROMPT).toContain('Answer only from the numbered sources');
    expect(SYSTEM_PROMPT).toContain('"refused"');
  });
});
