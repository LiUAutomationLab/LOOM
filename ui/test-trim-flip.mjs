// TG-246 (2026-12-09): Trim by plane shows a flip arrow on the cutting plane toward the kept side; a click on it keeps the other side.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { trimFlipFor, trimFlipped, trimKeptSide } from './src/trimFlip.js';

const plane = { origin: [0, 0, 0.05], normal: [0, 0, 2] };

test('the arrow points along the normal for keep above, against it for below', () => {
  assert.deepEqual(trimKeptSide(plane, {}).direction, [0, 0, 1]);
  assert.deepEqual(trimKeptSide(plane, { keep: '"below"' }).direction, [0, 0, -1]);
  assert.deepEqual(trimKeptSide(plane, {}).position, [0, 0, 0.05]);
});

test('a keepAt click decides the side and the arrow stands under the click, on the plane', () => {
  const side = trimKeptSide(plane, { keep: '"above"', keepAt: '[Pick(10 mm, 20 mm, 0 mm, 0, 0, 1)]' });
  assert.equal(side.sign, -1);
  assert.deepEqual(side.direction, [0, 0, -1]);
  side.position.forEach((part, index) => assert.ok(Math.abs(part - [0.01, 0.02, 0.05][index]) < 1e-9));
});

test('flipping keeps the other side and clears keepAt', () => {
  assert.deepEqual(trimFlipped(plane, {}), { keep: '"below"', keepAt: '' });
  assert.deepEqual(trimFlipped(plane, { keep: '"below"' }), { keep: '"above"', keepAt: '' });
  assert.deepEqual(trimFlipped(plane, { keepAt: '[Pick(0 mm, 0 mm, 0 mm, 0, 0, 1)]' }), { keep: '"above"', keepAt: '' });
  assert.deepEqual(trimFlipped(null, { keep: '"below"' }), { keep: '"above"', keepAt: '' });
});

test('without a click the arrow stands where the plane meets the middle of the part', () => {
  assert.deepEqual(trimKeptSide(plane, {}, [0, 0, 0, 0.2, 0.2, 0.1]).position, [0.1, 0.1, 0.05]);
});

test('no plane, no arrow; only Trim by plane has it', () => {
  assert.equal(trimKeptSide(null, {}), null);
  assert.equal(trimKeptSide({ origin: [0, 0, 0], normal: [0, 0, 0] }, {}), null);
  assert.ok(trimFlipFor('Geometry.Operations.TrimByPlane'));
  assert.ok(!trimFlipFor('Geometry.Operations.SplitSolid'));
});

test('the panel sends the arrow and listens for its click; the view places it from the panel', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /trimFlipFor\(module\.class\)/);
  assert.match(form, /'mt-flange-flip-state', \{ detail: trimSide \? \{ flip: false, at:/);
  assert.match(form, /\.\.\.trimFlipped\(trimPlaneRef\.current, previous\)/);
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /else if \(flipState\.at\) \{/);
});
