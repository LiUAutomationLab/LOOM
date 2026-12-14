import assert from 'node:assert/strict';
import test from 'node:test';
import { edgesOf, mirrorEdges, pointAt, readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { dynamicMirror, pickFits } from './src/sketch/sketchTools.js';

// Pass 10: the origin's own axes (H and V) are lines a mirror can work about; no centre line has to be drawn on them.
const base = () => readSketch(['point a 20mm 5mm', 'point b 30mm 15mm', 'line l1 a b'], []);

test('mirror about the origin\'s vertical axis puts the copy across it, held by symmetric rules to V', () => {
  const m = mirrorEdges(base(), ['l1'], 'V', true);
  const lines = edgesOf(m).filter(edge => edge.t === 'line');
  assert.equal(lines.length, 2);
  const copy = lines.find(edge => edge.name !== 'l1'), a = pointAt(m, copy.a), b = pointAt(m, copy.b);
  assert.deepEqual([a.u, a.v, b.u, b.v].map(value => Math.round(value * 1e6) / 1e6), [-0.02, 0.005, -0.03, 0.015]);
  assert.ok(writeSketch(m).some(text => /^symmetric\s+\S+\s+\S+\s+V$/.test(text)), 'linked: a symmetric rule about V');
});

test('mirror about H flips v, and a copy-only mirror writes no rule', () => {
  const m = mirrorEdges(base(), ['l1'], 'H', false);
  const copy = edgesOf(m).find(edge => edge.t === 'line' && edge.name !== 'l1');
  assert.equal(pointAt(m, copy.a).v, -0.005);
  assert.equal(writeSketch(m).some(text => /^symmetric/.test(text)), false);
});

test('the line step accepts an origin axis, and dynamic mirror about one does not end at once', () => {
  assert.deepEqual(pickFits(base(), 'line', { edge: 'V' }), { ok: true });
  const seen = new Set(edgesOf(base()).map(edge => edge.name));
  assert.equal(dynamicMirror(base(), 'V', seen).gone, false);
  const more = readSketch(['point a 20mm 5mm', 'point b 30mm 15mm', 'line l1 a b', 'point c 40mm 5mm', 'point d 50mm 5mm', 'line l2 c d'], []);
  const out = dynamicMirror(more, 'V', seen);
  assert.equal(edgesOf(out.model).filter(edge => edge.t === 'line').length, 3, 'the new line l2 got its mirror image');
});

test('an ellipse is mirrored too (it was silently skipped): its long axis turns with the mirror, linked it keeps the same half-axis entries', () => {
  const m = readSketch(['point c -35mm 5mm', 'ellipse el1 c 12mm 6mm 30', 'dim major el1 #0', 'dim minor el1 #1'], ['12 mm', '6 mm']);
  const linked = writeSketch(mirrorEdges(m, ['el1'], 'V', true));
  assert.ok(linked.includes('ellipse el2 p1 12mm 6mm 150'), 'mirrored in V: 30 degrees becomes 150');
  assert.ok(linked.includes('dim major el2 #0') && linked.includes('dim minor el2 #1'));
  const flat = writeSketch(mirrorEdges(m, ['el1'], 'H', false));
  assert.ok(flat.includes('ellipse el2 p1 12mm 6mm -30'), 'mirrored in H: 30 becomes -30');
  assert.equal(flat.some(text => /^dim .* el2/.test(text)), false, 'copy only: its sizes are its own');
});
