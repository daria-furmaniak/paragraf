import { assembleArticle } from './assemble-article.js';

const HEAD = 'Kodeks pracy › DZIAŁ DRUGI › Art. 29';

describe('assembleArticle', () => {
  it('joins paragraphs under one heading', () => {
    const result = assembleArticle(
      [
        { content: `${HEAD} § 1\nPierwszy.`, isHit: true },
        { content: `${HEAD} § 1[1]\nDrugi.`, isHit: false },
      ],
      1000,
    );
    expect(result).toBe(`${HEAD}\n§ 1. Pierwszy.\n§ 1[1]. Drugi.`);
  });

  it('labels only the first part of a split paragraph', () => {
    const result = assembleArticle(
      [
        { content: `${HEAD} § 3\nCzęść 1.`, isHit: false },
        { content: `${HEAD} § 3\nCzęść 2.`, isHit: true },
      ],
      1000,
    );
    expect(result).toBe(`${HEAD}\n§ 3. Część 1.\nCzęść 2.`);
  });

  it('handles an article without paragraphs', () => {
    expect(assembleArticle([{ content: 'X › Art. 2\nPracownikiem jest…', isHit: true }], 1000)).toBe(
      'X › Art. 2\nPracownikiem jest…',
    );
  });

  it('keeps only hits, with gaps, when the article is too long', () => {
    const result = assembleArticle(
      [
        { content: `${HEAD} § 1\n${'a'.repeat(50)}`, isHit: false },
        { content: `${HEAD} § 2\nTrafienie.`, isHit: true },
        { content: `${HEAD} § 3\n${'b'.repeat(50)}`, isHit: false },
      ],
      100,
    );
    expect(result).toBe(`${HEAD}\n[…]\n§ 2. Trafienie.\n[…]`);
  });
});
