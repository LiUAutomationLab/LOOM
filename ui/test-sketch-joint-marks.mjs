import assert from 'node:assert/strict';
import test from 'node:test';
import { jointOf, readSketch } from './src/sketch/sketchModel.js';

// A slot drawn by hand: two lines and two arcs, each arc tangent to both lines. Each tangent is marked once where its two edges meet.
const slot = readSketch([
  'point a 0mm 0mm', 'point b 40mm 0mm', 'point c 40mm 10mm', 'point d 0mm 10mm', 'point e 40mm 5mm', 'point f 0mm 5mm',
  'point b2 40mm 0mm',
  'line l1 a b', 'line l2 c d', 'arc a1 e b2 c', 'arc a2 f d a',
]);
const at = refs => jointOf(slot, refs)?.map(v => Math.round(v * 1e6));

test('two edges sharing an end meet there', () => {
  assert.deepEqual(at(['l2', 'a1']), [40000, 10000]);
  assert.deepEqual(at(['a2', 'l1']), [0, 0]);
});

test('two ends at the same place count as meeting', () => {
  assert.deepEqual(at(['l1', 'a1']), [40000, 0]);
});

test('edges that do not touch have no joint, so their rule is marked on each', () => {
  assert.equal(jointOf(slot, ['l1', 'l2']), null);
  assert.equal(jointOf(slot, ['l1']), null);
  assert.equal(jointOf(slot, ['l1', 'gone']), null);
});

test('a line square to a centre line it starts on meets it there (one mark, not two)', () => {
  const shaft = readSketch(['point p1 0mm 20mm', 'point e 100mm 0mm', 'axis ax1 O e', 'line l1 O p1']);
  assert.deepEqual(jointOf(shaft, ['l1', 'ax1']).map(v => Math.round(v * 1e6)), [0, 0]);
});

test('a centre rectangle\'s four helper rules are one group at its centre (pass 5: six marks)', async () => {
  const { centredGroups } = await import('./src/sketch/sketchModel.js');
  const rect = readSketch(['point p1 -30mm -20mm', 'point p2 30mm -20mm', 'point p3 30mm 20mm', 'point p4 -30mm 20mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1',
    'horizontal l1', 'vertical l2', 'horizontal l3', 'vertical l4', 'point p5 0mm -20mm', 'point p6 -30mm 0mm', 'midpoint p5 l1', 'vertical O p5', 'midpoint p6 l4', 'horizontal O p6']);
  const groups = centredGroups(rect);
  assert.equal(groups.length, 1);
  assert.equal(groups[0].centre, 'O');
  assert.deepEqual(groups[0].rules.map(index => rect.items[index].t).sort(), ['horizontal', 'midpoint', 'midpoint', 'vertical']);
  assert.deepEqual(groups[0].helpers.sort(), ['p5', 'p6'], 'the held points nothing else uses go with it');
  assert.deepEqual(centredGroups(readSketch(['point a 0mm 0mm', 'point b 10mm 0mm', 'line l1 a b', 'horizontal l1'])), [], 'plain H and V rules are not a centre');
});
