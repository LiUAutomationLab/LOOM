import { test } from 'node:test';
import assert from 'node:assert/strict';
import { qualityLine, triedText } from './src/qualityCard.js';

const card = extra => ({ score: 90, resized: ['length'], not_tried: [], faults: [], ...extra });
test('the line says the score, what was mended, what is left and what was not tried', () => {
  assert.equal(qualityLine(null), '');
  assert.equal(qualityLine(card({})), 'Build quality 90 of 100');
  assert.equal(qualityLine(card({ told: [{ mended: true }, { mended: false }], faults: [{ level: 'medium' }, { level: 'low' }], not_tried: ['width'] })),
    'Build quality 90 of 100 · 1 of 2 findings mended · 1 thing to look at · 1 size not tried');
});
test('a fault that was there before the build is not counted as left by it', () => {
  assert.equal(qualityLine(card({ faults: [{ level: 'high', old: true }] })), 'Build quality 90 of 100');
});
test('a card without any size changed says so instead of passing for a full check', () => {
  assert.match(qualityLine(card({ resized: [] })), /no size was changed/);
  assert.match(triedText(card({ resized: [], not_tried: ['rake'] })), /^0 sizes changed .* No time for rake/);
});

test('a size named in the card opens the Parameters window the way the ribbon does: no mt-action of that name is heard', async () => {
  const { readFile } = await import('node:fs/promises');
  const card = await readFile(new URL('./src/QualityCard.jsx', import.meta.url), 'utf8');
  assert.match(card, /runAction\('parameters'\)/);
  assert.doesNotMatch(card, /mt-action'[^\n]*action: 'parameters'/);
});
