// A fastener takes its size, length and grip from the hole clicked (hand test 2026-12-13, GAP-104, 106, 107): src/fastenerFit.js.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { fitAnswer, fitQuestion, typedByHand } from './src/fastenerFit.js';
import { oneOfUnset } from './src/constructionInputs.js';

const STACK = 'Geometry.Hardware.IsoFastenerStack', opened = { size: '"M6"', grip: '12 mm', clamped: '[a.solid, b.solid, c.solid]' };
const clicked = { ...opened, axisAt: '[Pick(1 mm, 2 mm, 3 mm)]' }, found = { size: '"M8"', grip: '25 mm', clamped: '[a.solid, b.solid]', bore: 9, tapped: false };

test('nothing is ready while no hole is clicked', () => {
  for (const name of ['IsoFastenerStack', 'IsoScrew', 'IsoHexBolt', 'IsoNut', 'IsoWasher']) {
    assert.equal(oneOfUnset(`Geometry.Hardware.${name}`, { axisAt: '[]' }), 'axisAt');
    assert.equal(oneOfUnset(`Geometry.Hardware.${name}`, { axisAt: '[Pick(0, 0, 0)]' }), null);
    assert.equal(oneOfUnset(`Geometry.Hardware.${name}`, { axis: 'Origin.Z' }), null);
  }
  assert.equal(fitQuestion(STACK, opened, opened), null);
});

test('the rows take the size and grip of the hole', () => {
  assert.deepEqual(fitQuestion(STACK, clicked, opened), { class: STACK, at: clicked.axisAt });
  const { rows, said } = fitAnswer(found, clicked, opened);
  assert.deepEqual(rows, { size: '"M8"', grip: '25 mm', clamped: '[a.solid, b.solid]' });
  assert.equal(said, 'M8 for this 9 mm hole, 25 mm to clamp');
  const next = { ...clicked, ...rows };      // another hole after it: still the panel's own values
  assert.equal(fitAnswer({ ...found, size: '"M10"' }, next, { ...opened, ...rows }).rows.size, '"M10"');
});

test('what the user typed stays, and the length goes with the size chosen', () => {
  const typed = { ...clicked, size: '"M5"' };
  assert.equal(typedByHand('size', typed, opened), true);
  assert.equal(fitQuestion(STACK, typed, opened).size, '"M5"');
  assert.equal(fitAnswer({ ...found, size: '"M5"' }, typed, opened).rows.size, undefined);
  assert.equal(fitAnswer(found, { ...clicked, grip: '18 mm' }, opened).rows.grip, undefined);
});

test('a hole that takes no screw is told, and nothing is filled', () => {
  assert.deepEqual(fitAnswer({ why: 'The last part is tapped' }, clicked, opened), { rows: {}, said: 'The last part is tapped' });
  assert.deepEqual(fitAnswer({}, clicked, opened), { rows: {}, said: '' });
});

test('OK waits for the answer', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /!missing\.length && !fitting/);
});
