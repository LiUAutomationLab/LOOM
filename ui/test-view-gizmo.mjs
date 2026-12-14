import assert from 'node:assert/strict';
import test from 'node:test';
import { GIZMO_ENDS, gizmoEnds, intoCamera } from './src/viewGizmo.js';

const near = (actual, expected) => actual.forEach((value, index) => assert.ok(Math.abs(value - expected[index]) < 1e-9, `${actual} vs ${expected}`));
const byId = (ends, id) => ends.find(end => end.id === id);

test('a camera with no turn looks along scene -Z: model +X is right, model +Z is up, model -Y points at the viewer', () => {
  const ends = gizmoEnds([0, 0, 0, 1], 10);
  near([byId(ends, 'right').x, byId(ends, 'right').y], [10, 0]);
  near([byId(ends, 'top').x, byId(ends, 'top').y], [0, -10]);   // screen y grows downward, so "up" is negative
  assert.ok(Math.abs(byId(ends, 'front').depth - 1) < 1e-9);    // the camera sits at model -Y (the Front view)
});

test('the six ends come in opposite pairs and are sorted far to near', () => {
  const ends = gizmoEnds([0.2, 0.3, 0.1, Math.sqrt(1 - 0.14)], 1);
  assert.equal(ends.length, GIZMO_ENDS.length);
  for (let index = 1; index < ends.length; index++) assert.ok(ends[index].depth >= ends[index - 1].depth);
  for (const id of ['right', 'back', 'top']) {
    const other = { right: 'left', back: 'front', top: 'bottom' }[id];
    near([byId(ends, id).x + byId(ends, other).x, byId(ends, id).y + byId(ends, other).y, byId(ends, id).depth + byId(ends, other).depth], [0, 0, 0]);
  }
});

test('turning the camera 90 degrees about scene Y brings the model +X end to the viewer', () => {
  // A camera turned +90 degrees about Y looks along -X from +X: its quaternion is [0, sin45, 0, cos45].
  const s = Math.SQRT1_2;
  near(intoCamera([0, s, 0, s], [1, 0, 0]), [0, 0, 1]);   // that camera sits on the +X side, so +X points at it
  assert.ok(Math.abs(byId(gizmoEnds([0, s, 0, s], 1), 'right').depth - 1) < 1e-9);
});
