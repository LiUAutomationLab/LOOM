import assert from 'node:assert/strict';
import { test } from 'node:test';
import { sketchChecks } from './src/sketch/sketchChecks.js';
import { readSketch } from './src/sketch/sketchModel.js';

const kinds = model => sketchChecks(model).map(row => row.kind).sort();

test('a closed rectangle has nothing to report', () => {
  const box = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.1 0.05', 'point d 0 0.05', 'line l1 a b', 'line l2 b c', 'line l3 c d', 'line l4 d a']);
  assert.deepEqual(sketchChecks(box), []);
});

test('an open contour names its two loose ends and where they are', () => {
  const open = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.1 0.05', 'point d 0 0.05', 'line l1 a b', 'line l2 b c', 'line l3 c d']);
  const found = sketchChecks(open);
  assert.deepEqual(found.map(row => row.kind), ['open', 'open']);
  assert.ok(found.some(row => row.at[0] === 0 && row.at[1] === 0 && /Open end at 0, 0 mm/.test(row.message)));
  assert.ok(found.some(row => row.at[1] === 0.05 && /50 mm/.test(row.message)));
});

test('two lines that cross are reported at the crossing', () => {
  const x = readSketch(['point a -0.1 0', 'point b 0.1 0', 'point c 0 -0.1', 'point d 0 0.1', 'line h a b', 'line v c d']);
  const found = sketchChecks(x).filter(row => row.kind === 'cross');
  assert.equal(found.length, 1);
  assert.deepEqual(found[0].at.map(value => Math.round(value * 1e9) / 1e9), [0, 0]);
  assert.deepEqual(found[0].edges, ['h', 'v']);
  assert.match(found[0].message, /h crosses v at 0, 0 mm/);
});

test('a corner where two lines meet at their ends is not a crossing', () => {
  const corner = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.1 0.1', 'line h a b', 'line v b c']);
  assert.equal(sketchChecks(corner).some(row => row.kind === 'cross' || row.kind === 'overlap'), false);
});

test('two lines on one line that share a stretch overlap, at the middle of it', () => {
  const over = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.06 0', 'point d 0.2 0', 'line h a b', 'line g c d']);
  const found = sketchChecks(over).filter(row => row.kind === 'overlap');
  assert.equal(found.length, 1);
  assert.ok(Math.abs(found[0].at[0] - 0.08) < 1e-9);
  assert.match(found[0].message, /h and g overlap near 80, 0 mm/);
});

test('lines that only touch end to end on a line are not an overlap; construction shapes are ignored', () => {
  const touch = readSketch(['point a 0 0', 'point b 0.1 0', 'point c 0.2 0', 'line h a b', 'line g b c']);
  assert.equal(sketchChecks(touch).some(row => row.kind === 'overlap'), false);
  const guide = readSketch(['point a -0.1 0', 'point b 0.1 0', 'point c 0 -0.1', 'point d 0 0.1', 'line h a b', 'line v c d', 'construction v']);
  assert.equal(sketchChecks(guide).some(row => row.kind === 'cross'), false);
});

test('a circle crossed by a line is reported once, and a circle alone is fine', () => {
  const m = readSketch(['point c 0 0', 'circle k c 0.05', 'point a -0.1 0', 'point b 0.1 0', 'line h a b']);
  assert.deepEqual(kinds(m).filter(kind => kind === 'cross'), ['cross']);
  const ring = readSketch(['point c 0 0', 'circle k c 0.05']);
  assert.deepEqual(sketchChecks(ring), []);
});
