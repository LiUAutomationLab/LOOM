import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch, removeSelected } from './src/sketch/sketchModel.js';

// Pass 9: deleting a shape took only the shape, its end points stayed as loose points. They go with it unless something else uses them.
const names = model => model.items.filter(item => item.t === 'point').map(item => item.name).sort();

test('a deleted line takes its end points; a point shared with another line stays', () => {
  const m = readSketch(['point a 0 0', 'point b 10mm 0', 'point c 10mm 10mm', 'line l1 a b', 'line l2 b c'], []);
  const gone = removeSelected(m, new Set(['e:l1']));
  assert.deepEqual(names(gone), ['b', 'c'], 'a is gone, b still ends l2');
  assert.deepEqual(names(removeSelected(gone, new Set(['e:l2']))), []);
});

test('a spline takes its points, a circle keeps its centre (it may be a point placed on purpose)', () => {
  const m = readSketch(['point p 5mm 5mm', 'circle c1 p 3mm', 'point s1 0 0', 'point s2 10mm 5mm', 'point s3 20mm 0', 'spline sp s1 s2 s3'], []);
  assert.deepEqual(names(removeSelected(m, new Set(['e:c1']))), ['p', 's1', 's2', 's3']);
  assert.deepEqual(names(removeSelected(m, new Set(['e:sp']))), ['p']);
});

test('a point that is dimensioned, or a point drawn on its own, is kept', () => {
  const m = readSketch(['point a 0 0', 'point b 10mm 0', 'point z 30mm 30mm', 'line l1 a b', 'dim distance a b #0'], ['10 mm']);
  const gone = removeSelected(m, new Set(['e:l1']));
  assert.ok(names(gone).includes('z'), 'a free point drawn on its own stays');
  const lonely = readSketch(['point a 0 0', 'point b 10mm 0', 'point q 3mm 3mm', 'line l1 a b', 'dim distance a q #0'], ['3 mm']);
  assert.ok(names(removeSelected(lonely, new Set(['e:l1']))).includes('a'), 'a still carries a dimension');
});
