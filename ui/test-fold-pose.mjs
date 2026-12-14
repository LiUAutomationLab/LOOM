import assert from 'node:assert/strict';
import test from 'node:test';
import { DURATION, foldPoses, loopTime } from './src/forming/foldPose.js';

const id = name => `geometry_mt_outputs.${name}`;

test('fold poses: everything is at rest at time zero', () => {
  const poses = foldPoses(0, -35, 35);
  assert.deepEqual(poses[id('creaseWheel')].move, [0, 0, -0]);
  for (const name of ['sheetLeft', 'sheetRight', 'leftCone', 'rightCone']) assert.equal(Math.abs(poses[id(name)].angle), 0);
});

test('fold poses: the wheel is down 11 mm after 0.1 s and the flaps have not moved yet', () => {
  const poses = foldPoses(0.1, -35, 35);
  assert.ok(Math.abs(poses[id('creaseWheel')].move[2] + 0.011) < 1e-12);
  assert.equal(poses[id('sheetLeft')].angle, 0);
  assert.deepEqual(poses[id('sheetLeft')].move, poses[id('creaseWheel')].move);   // the crease goes down with the wheel
});

test('fold poses: at 3 s the flaps rise by 0.45 of the cone angle, one each way, and the cones have turned through their speed times 3', () => {
  const poses = foldPoses(3, -35, 35), degrees = radians => radians * 180 / Math.PI;
  assert.ok(Math.abs(degrees(poses[id('sheetLeft')].angle) - 0.45 * 35 * 2.9) < 1e-9);
  assert.ok(Math.abs(degrees(poses[id('sheetRight')].angle) + 0.45 * 35 * 2.9) < 1e-9);
  assert.ok(Math.abs(degrees(poses[id('leftCone')].angle) + 105) < 1e-9);
  assert.ok(Math.abs(degrees(poses[id('rightCone')].angle) - 105) < 1e-9);
});

test('fold poses: faster cones fold further; time outside 0 to 3 s is clamped; cone axes are unit vectors leaning inwards', () => {
  assert.ok(foldPoses(3, -40, 40)[id('sheetLeft')].angle > foldPoses(3, -30, 30)[id('sheetLeft')].angle);
  assert.deepEqual(foldPoses(9, -35, 35), foldPoses(3, -35, 35));
  const left = foldPoses(1, -35, 35)[id('leftCone')].axis, right = foldPoses(1, -35, 35)[id('rightCone')].axis;
  assert.ok(Math.abs(Math.hypot(...left) - 1) < 1e-12 && left[0] > 0 && right[0] < 0 && left[2] > 0);
});

test('loop clock: runs 0 to 3 s in four seconds, holds, then repeats', () => {
  assert.equal(loopTime(0), 0);
  assert.ok(Math.abs(loopTime(2000) - 1.5) < 1e-12);
  assert.equal(loopTime(4500), DURATION);
  assert.ok(loopTime(5500) < 0.5);
});
