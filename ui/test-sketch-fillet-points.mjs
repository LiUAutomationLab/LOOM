import assert from 'node:assert/strict';
import { addEdge, applySolved, derivedPointsOf, mergePoints, pointAt, readSketch, writeSketch } from './src/sketch/sketchModel.js';

// Hand build item 32c: a Fillet-tool arc's ends and centre are named points the editor can use like any other (the language already lets
// statements name f1.t1, f1.t2 and f1.c). They come from the solve, are never written as statements of their own, and old sketches are unchanged.
const entities = ['point a 0mm 0mm', 'point b 40mm 0mm', 'point c 40mm 20mm', 'point d 0mm 20mm', 'line l1 a b', 'line l2 b c', 'line l3 c d', 'line l4 d a', 'fillet f1 c 0.005'];
const read = readSketch(entities);
assert.deepEqual(writeSketch(read), entities, 'a sketch with a fillet reads and writes back unchanged');
const solved = applySolved(read, { a: [0, 0], b: [0.04, 0], c: [0.04, 0.02], d: [0, 0.02], 'f1.t1': [0.04, 0.015], 'f1.t2': [0.035, 0.02], 'f1.c': [0.035, 0.015] });
assert.deepEqual(derivedPointsOf(solved).map(point => point.name).sort(), ['f1.c', 'f1.t1', 'f1.t2']);
assert.equal(pointAt(solved, 'f1.t1').u, 0.04, 'a fillet end is found by name');
assert.deepEqual(writeSketch(solved), entities, 'the fillet points are not written as statements');

// a line started on the fillet's end names it
const [withLine] = addEdge({ ...solved, items: [...solved.items, { t: 'point', name: 'q', u: 0.06, v: 0.03 }] }, 'line', { a: 'f1.t1', b: 'q' });
assert.ok(writeSketch(withLine).includes('line l5 f1.t1 q'));
// Coincident with a fillet end keeps the fillet's point: the user's point joins it, whichever was clicked first
for (const [keep, drop] of [['q', 'f1.t2'], ['f1.t2', 'q']]) {
  const joined = mergePoints({ ...solved, items: [...solved.items, { t: 'point', name: 'q', u: 0.03, v: 0.03 }, { t: 'line', name: 'l9', a: 'q', b: 'a' }] }, keep, drop);
  assert.ok(writeSketch(joined).includes('line l9 f1.t2 a'), `${keep} + ${drop}`);
  assert.ok(!joined.items.some(item => item.t === 'point' && item.name === 'q'));
}
// a solve after the fillet is deleted forgets its points
assert.equal(derivedPointsOf(applySolved({ ...solved, items: solved.items.filter(item => item.t !== 'fillet') }, { 'f1.t1': [0, 0] })).length, 0);
console.log('sketch fillet points: ok');
