import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mendText, overlapText, qualityLine, qualityParts, triedText } from './src/qualityCard.js';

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
test('one finding can be handed to the Chat', () => {
  assert.equal(mendText({ title: 'A part is not held', where: ['wheel_1'], detail: 'wheel_1 is put in place by coordinates' }),
    '/live Mend this in the open model and change nothing else: A part is not held (wheel_1). wheel_1 is put in place by coordinates');
});
test('a card says when it did not look whether parts run into each other', () => {
  const overlaps = { state: 'checked', why: '', checked: 3, of: 3, allowed: 0, thin: 0, unmeasured: 0 };
  assert.equal(overlapText(card({})), '');
  assert.equal(overlapText(card({ overlaps })), '3 pairs of parts checked for running into each other.');
  assert.match(overlapText(card({ overlaps: { ...overlaps, allowed: 1, thin: 2 } })), /Not counted: 1 meant to be there, 2 thin, such as a press fit\./);
  assert.match(overlapText(card({ overlaps: { ...overlaps, state: 'partly', why: 'it ran out of time', of: 9 } })), /^Only 3 of 9 pairs .* ran out of time\.$/);
  assert.match(overlapText(card({ overlaps: { ...overlaps, state: 'unchecked', why: 'it ran out of time' } })), /^Not checked whether/);
  assert.equal(qualityLine(card({ overlaps })), 'Build quality 90 of 100');
  assert.equal(qualityLine(card({ overlaps: { ...overlaps, state: 'unchecked' } })), 'Build quality 90 of 100 · overlaps not checked');
  assert.equal(qualityParts(card({ score: 100, overlaps: { ...overlaps, state: 'partly' } }))[0].tone, 'fair');   // never a green 100 that did not look at every pair (HB-014)
  assert.equal(qualityParts(card({ score: 100, overlaps }))[0].tone, 'good');
});
