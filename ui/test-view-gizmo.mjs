import assert from 'node:assert/strict';
import test from 'node:test';
import { GIZMO_ENDS, GIZMO_RINGS, gizmoEnds, gizmoRing, intoCamera, isFarEnd } from './src/viewGizmo.js';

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

test("the globe's circles: the front half runs through the points that face the viewer", () => {
  for (const q of [[0.2, 0.3, 0.1], [-0.5, 0.1, 0.4], [0.35, -0.6, 0.2], [0.1, 0.1, -0.7]].map(v => [...v, Math.sqrt(1 - v.reduce((sum, n) => sum + n * n, 0))])) {
    for (const ring of GIZMO_RINGS) {
      const { front, back } = gizmoRing(q, ring.model, 100);
      const [x1, y1, rx, ry, turn, , sweep, x2, y2] = front.match(/-?[\d.]+/g).map(Number);
      assert.notEqual(sweep, Number(back.match(/-?[\d.]+/g)[6]), 'the two halves go opposite ways');
      assert.ok(Math.abs(x1 + x2) < 0.2 && Math.abs(y1 + y2) < 0.2 && Math.abs(Math.hypot(x1, y1) - 100) < 0.2);
      // the middle of the drawn arc, a quarter turn on from its start along the ellipse
      const t = turn * Math.PI / 180, side = sweep ? 1 : -1, mx = -Math.sin(t) * ry * side, my = Math.cos(t) * ry * side;
      const points = [...Array(720)].map((_, i) => { const a = i / 360 * Math.PI, [c, s] = [Math.cos(a), Math.sin(a)];
        return ring.id === 'X' ? [0, c, s] : ring.id === 'Y' ? [c, 0, s] : [c, s, 0]; });
      const nearest = gizmoEnds(q, 100, points.map(model => ({ model }))).at(-1);
      assert.ok(Math.hypot(nearest.x - mx, nearest.y - my) < 1.5, `${ring.id}: ${mx},${my} vs ${nearest.x},${nearest.y}`);
    }
  }
  assert.equal(gizmoRing([0, 0, 0, 1], [0, 1, 0], 40).back, '');   // the Front view looks straight at the circle around Y
});

test('an end is far when it is behind the globe', () => {
  const ends = gizmoEnds([0, 0, 0, 1], 1);
  assert.equal(isFarEnd(byId(ends, 'back')), true); assert.equal(isFarEnd(byId(ends, 'front')), false); assert.equal(isFarEnd(byId(ends, 'right')), false);
});
