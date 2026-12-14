import assert from 'node:assert/strict';
import test from 'node:test';
import { rectOf, segmentTouchesRect, chainSelected, triangleSetSelected, pointSelected, boxKinds } from './src/boxPick.js';

const r = rectOf([10, 10], [50, 40]);
test('rect from two corners in any order', () => { assert.deepEqual(rectOf([50, 40], [10, 10]), r); assert.deepEqual(r, { x0: 10, y0: 10, x1: 50, y1: 40 }); });
test('segment against box', () => {
  assert.ok(segmentTouchesRect([0, 25], [60, 25], r));      // crosses through
  assert.ok(segmentTouchesRect([20, 20], [30, 30], r));     // inside
  assert.ok(!segmentTouchesRect([0, 0], [5, 60], r));       // beside
  assert.ok(!segmentTouchesRect([0, 50], [60, 50], r));     // below, parallel
  assert.ok(segmentTouchesRect([0, 10], [60, 10], r));      // along the edge
});
test('edge chains: window needs all inside, crossing needs a touch', () => {
  const inside = [[[20, 20], [30, 20]], [[30, 20], [40, 30]]], half = [[[20, 20], [30, 20]], [[30, 20], [90, 20]]];
  assert.ok(chainSelected(inside, r, false)); assert.ok(chainSelected(inside, r, true));
  assert.ok(!chainSelected(half, r, false)); assert.ok(chainSelected(half, r, true));
  assert.ok(!chainSelected([[[100, 100], [120, 100]]], r, true));
  assert.ok(!chainSelected([], r, true));
});
test('corners', () => { assert.ok(pointSelected([20, 20], r)); assert.ok(!pointSelected([5, 20], r)); });
test('faces: window needs every corner inside, crossing any touch or the box inside the face', () => {
  const small = [[[20, 20], [30, 20], [20, 30]]], big = [[[0, 0], [200, 0], [0, 200]]], beside = [[[100, 100], [120, 100], [100, 120]]];
  assert.ok(triangleSetSelected(small, r, false)); assert.ok(triangleSetSelected(small, r, true));
  assert.ok(!triangleSetSelected(big, r, false)); assert.ok(triangleSetSelected(big, r, true));   // the box sits wholly inside the big face
  assert.ok(!triangleSetSelected(beside, r, true));
});
test('what each pick mode boxes', () => {
  assert.deepEqual(boxKinds('body'), []); assert.deepEqual(boxKinds('edge'), ['edge']);
  assert.deepEqual(boxKinds('vertex'), ['vertex']); assert.deepEqual(boxKinds('all'), ['vertex', 'edge', 'face']);
});
