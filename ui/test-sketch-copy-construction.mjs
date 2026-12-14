import assert from 'node:assert/strict';
import test from 'node:test';
import { edgesOf, isConstruction, mirrorEdges, patternEdges, readSketch } from './src/sketch/sketchModel.js';
import { clipboardOf, copySelected, pasteClipboard } from './src/sketch/sketchTools.js';
import { circularPattern } from './src/sketch/sketchGaps.js';

// Pass 11: a copy of construction geometry is construction. A mirrored polygon's own circle was copied as a real circle and the profile
// of the sketch stopped being valid (the extrude said "did not produce a valid solid").
const base = () => readSketch(['point c 0mm 17mm', 'circle k c 10mm', 'construction k', 'point a 10mm 17mm', 'point b 5mm 25mm', 'line l1 a b'], []);
const flags = m => edgesOf(m).map(edge => [edge.name, isConstruction(m, edge.name)]);

test('Mirror (copy and linked) keeps construction geometry construction', () => {
  for (const linked of [false, true]) {
    const m = mirrorEdges(base(), ['k', 'l1'], 'H', linked);
    const copies = edgesOf(m).filter(edge => !['k', 'l1'].includes(edge.name));
    assert.equal(copies.length, 2);
    for (const edge of copies) assert.equal(isConstruction(m, edge.name), edge.t === 'circle', `${edge.name} (${edge.t}) linked=${linked}`);
  }
});

test('Pattern and Copy keep it too', () => {
  const m = patternEdges(base(), ['k', 'l1'], 3, 0.05, 0, false);
  assert.deepEqual(flags(m).filter(([, on]) => on).length, 3, 'three circles, all construction');
  const moved = copySelected(base(), new Set(['e:k', 'e:l1']), (u, v) => [u + 0.05, v]);
  assert.equal(flags(moved).filter(([, on]) => on).length, 2);
});

test('Circular pattern and paste keep it', () => {
  const m = circularPattern(base(), ['k', 'l1'], [0, 0], 3, 360, [], null);
  assert.equal(flags(m).filter(([, on]) => on).length, 3);
  const clip = clipboardOf(base(), new Set(['e:k', 'e:l1']));
  const pasted = pasteClipboard(base(), clip, 0.05, 0);
  assert.equal(flags(pasted).filter(([, on]) => on).length, 2);
});
