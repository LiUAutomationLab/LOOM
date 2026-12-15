// A minus sign puts a distance on the other side (audit DM-046); a zero length is told (DM-048).
import assert from 'node:assert/strict';
import test from 'node:test';
import { emptySketch, pointAt } from './src/sketch/sketchModel.js';
import { flipSide, startsNegative, vanishing } from './src/sketch/sketchFlip.js';

const near = (p, u, v) => assert.ok(Math.hypot(p.u - u, p.v - v) < 1e-12, JSON.stringify(p));

test('the point goes to the other side of the line or of the other point, and a held one is refused', () => {
  const model = { ...emptySketch(), items: [{ t: 'point', name: 'a', u: 0, v: 0, fixed: true }, { t: 'point', name: 'b', u: 1, v: 0, fixed: true }, { t: 'line', name: 'l', a: 'a', b: 'b' }, { t: 'point', name: 'p', u: 0.3, v: 0.2 }] };
  near(pointAt(flipSide(model, { kind: 'gap', a: 'p', b: 'l' }), 'p'), 0.3, -0.2);
  near(pointAt(flipSide(model, { kind: 'distance', a: 'p', b: 'a' }), 'p'), -0.3, -0.2);
  assert.equal(flipSide(model, { kind: 'distance', a: 'b', b: 'a' }), null);
  assert.equal(vanishing(model, { kind: 'distance', a: 'b', b: 'a' }).name, 'l');
  assert.equal(vanishing(model, { kind: 'distance', a: 'p', b: 'a' }), null);
  assert.deepEqual(['-5', ' - 5 mm', 'w = -5 mm', '5 - 2', 'inputs.a'].map(startsNegative), [true, true, true, false, false]);
});
