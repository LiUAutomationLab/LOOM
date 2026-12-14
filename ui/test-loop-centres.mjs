import assert from 'node:assert/strict';
import test from 'node:test';
import { loopCentre } from './src/loopCentres.js';

const ring = (cx, cy, r, n, z = 0) => Array.from({ length: n }, (_, i) => { const a = i / n * 2 * Math.PI, b = (i + 1) / n * 2 * Math.PI; return [[cx + r * Math.cos(a), cy + r * Math.sin(a), z], [cx + r * Math.cos(b), cy + r * Math.sin(b), z]]; });
const near = (a, b) => assert.ok(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < 1e-9, `${a} vs ${b}`);

test('a click near the middle of a hexagon lands on its centre', () => near(loopCentre(ring(0, 17, 10, 6), [0.8, 15.2, 0], 3), [0, 17, 0]));
test('a click near a round outline\'s middle lands on the centre; far from it nothing snaps', () => {
  const circle = ring(5, 5, 4, 24);
  near(loopCentre(circle, [5.5, 4.6, 0], 2), [5, 5, 0]);
  assert.equal(loopCentre(circle, [8, 5, 0], 2), null);
});
test('the smallest outline round the click wins, and another face\'s outline is ignored', () => {
  const both = [...ring(0, 0, 50, 4), ...ring(0, 17, 10, 6)];
  near(loopCentre(both, [0.5, 16.5, 0], 3), [0, 17, 0]);
  assert.equal(loopCentre(ring(0, 0, 10, 6), [0.2, 0.2, 4], 3), null);
});

test('segments in any order and either way round still make the outline', () => {
  const hex = ring(0, 17, 10, 6).map(([a, b], i) => (i % 2 ? [b, a] : [a, b]));
  const shuffled = [hex[3], hex[0], hex[5], hex[1], hex[4], hex[2]];
  near(loopCentre(shuffled, [0.8, 15.2, 0], 3), [0, 17, 0]);
});
