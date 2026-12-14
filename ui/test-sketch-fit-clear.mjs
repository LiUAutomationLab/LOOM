import assert from 'node:assert/strict';
import test from 'node:test';
import { fitView, overlayInsets } from './src/sketch/sketchInput.js';

const canvas = { left: 0, top: 100, right: 900, bottom: 700 };     // 900 x 600 px of drawing
const rect = (left, top, width, height) => ({ left, top, right: left + width, bottom: top + height });

test('the Browser panel at the left, the Finish bar on top and the view toolbar below narrow the drawing', () => {
  const insets = overlayInsets(canvas, [
    rect(10, 110, 230, 330),      // Browser panel: tall, narrow, at the left edge
    rect(340, 110, 240, 30),      // Cancel / Finish bar along the top
    rect(380, 650, 120, 30),      // view toolbar along the bottom
  ]);
  assert.deepEqual(insets, { left: 240, top: 40, right: 0, bottom: 50 });
});

test('a dialog over most of the drawing, something in the middle and things outside it change nothing', () => {
  assert.deepEqual(overlayInsets(canvas, [rect(50, 120, 800, 560), rect(400, 350, 100, 60), rect(950, 0, 200, 900)]), { left: 0, top: 0, right: 0, bottom: 0 });
});

test('Fit puts the sketch in the middle of the clear part, not under the panel', () => {
  const size = { w: 900, h: 600 }, spots = [[0, 0], [0.07, 0.05]];
  const plain = fitView(spots, size), clear = fitView(spots, size, 100, true, { left: 240, top: 40, right: 0, bottom: 50 });
  const left = view => view.ox + 0 * view.scale, right = view => view.ox + 0.07 * view.scale;
  assert.ok(left(plain) < 240, 'without insets the left end is under the panel');
  assert.ok(left(clear) >= 240 && right(clear) <= 900, 'with them the whole sketch is in the clear part');
  const top = clear.oy - 0.05 * clear.scale, bottom = clear.oy;
  assert.ok(top >= 40 && bottom <= 550);
  assert.ok(Math.abs((left(clear) + right(clear)) / 2 - (240 + 900) / 2) < 1e-6, 'centred across the clear width');
});

test('insets that would leave almost nothing still leave a usable drawing', () => {
  const view = fitView([[0, 0], [0.1, 0.1]], { w: 900, h: 600 }, 100, true, { left: 880, top: 0, right: 0, bottom: 0 });
  assert.ok(Number.isFinite(view.scale) && view.scale > 0);
  assert.ok(view.ox >= 0 && view.ox + 0.1 * view.scale <= 900);
});
