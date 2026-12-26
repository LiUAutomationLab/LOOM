import test from 'node:test';
import assert from 'node:assert/strict';
import { wrapPoint } from './src/decalWrap.js';

const can = { origin: [0.02, 0, 0.03], normal: [1, 0, 0], u: [0, 1, 0], wrap: { kind: 'cylinder', axis_point: [0, 0, 0], axis: [0, 0, 1], radius: 0.02 } };

test('a decal on a cylinder stays on it and keeps its length round the axis', () => {
  for (const s of [-0.03, -0.01, 0, 0.015, 0.03]) {
    const p = wrapPoint(can, s, 0.004);
    assert.ok(Math.abs(Math.hypot(p[0], p[1]) - 0.02) < 1e-9);          // on the surface
    assert.ok(Math.abs(Math.atan2(p[1], p[0]) * 0.02 - s) < 1e-9);      // the arc from the centre is the decal's own distance
    assert.ok(Math.abs(p[2] - 0.034) < 1e-9);                           // along the axis unchanged
  }
});

test('inside a bore the lift goes toward the axis, a flat face is unchanged', () => {
  const bore = { ...can, normal: [-1, 0, 0], u: [0, -1, 0] };
  assert.ok(Math.hypot(...wrapPoint(bore, 0, 0, 0.001).slice(0, 2)) < 0.02);
  assert.deepEqual(wrapPoint({ origin: [1, 2, 3], normal: [0, 0, 1], u: [1, 0, 0] }, 0.5, 0.25), [1.5, 2.25, 3]);
});

test('on a sphere the decal sags as the surface does', () => {
  const ball = { origin: [0, 0, 0.015], normal: [0, 0, 1], u: [1, 0, 0], wrap: { kind: 'double', radii: [0.015, 0.015] } };
  const p = wrapPoint(ball, 0.003, 0);
  assert.ok(Math.abs(Math.hypot(...p) - 0.015) < 2e-6);
});
