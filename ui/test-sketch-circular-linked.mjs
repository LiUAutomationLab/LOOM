import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch, writeItem } from './src/sketch/sketchModel.js';
import { circularPattern } from './src/sketch/sketchGaps.js';

// Pass 6 (bolt circle): a circular sketch pattern holds its copies round the centre, so a fully defined hole stays fully defined when patterned.
const hole = () => readSketch(['point p1 25mm 0mm', 'circle c1 p1 4mm'], []);

test('six holes round the origin: five copies, each tied by an equal ray and one shared 60 degree step', () => {
  const m = circularPattern(hole(), ['c1'], [0, 0], 6, 360, [], 'O');
  const circles = m.items.filter(item => item.t === 'circle'), angles = m.items.filter(item => item.t === 'dim' && item.kind === 'anglepts');
  assert.equal(circles.length, 6);
  assert.equal(angles.length, 5);
  assert.ok(angles.every(item => item.value === '@0'), 'every step shares the one angle entry');
  assert.deepEqual(m.angles, ['60 deg']);
  assert.equal(angles[0].a, 'p1'); assert.equal(angles[0].b, 'O');
  assert.equal(angles[1].a, angles[0].c, 'each copy is a step on from the one before');
  const rays = m.items.filter(item => item.t === 'construction').flatMap(item => item.refs);
  assert.equal(rays.length, 6, 'a construction ray to the original and to each copy');
  assert.equal(m.items.filter(item => item.t === 'equal').length, 10, 'five equal rays and five equal radii');
  for (const item of m.items) if (item.t !== 'point' || true) assert.ok(writeItem(item), 'every item writes');
});

test('a skipped copy leaves a plain angle across the gap; loose without a centre point', () => {
  const m = circularPattern(hole(), ['c1'], [0, 0], 6, 360, ['2'], 'O');
  const angles = m.items.filter(item => item.t === 'dim' && item.kind === 'anglepts').map(item => item.value);
  assert.deepEqual(angles, ['@0', '120', '@0', '@0']);
  const loose = circularPattern(hole(), ['c1'], [0, 0], 6, 360);
  assert.equal(loose.items.filter(item => item.t === 'dim').length, 0);
});
