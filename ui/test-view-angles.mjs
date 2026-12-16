import assert from 'node:assert/strict';
import test from 'node:test';
import { LENS, SNAP, SPIN_STOPS, TILT_STOPS, anglesOf, arcPoint, clampTilt, lensDistance, lensFromDrag, lensLabel, standBack, normaliseSpin, positionFor, snapTo, spinDelta, stepLens, stepSpin, stepStop, tapeTicks, tiltFromPoint } from './src/viewAngles.js';
import { presetPose } from './src/namedViews.js';

const near = (a, b, tolerance = 1e-6) => assert.ok(Math.abs(a - b) <= tolerance, `${a} is not ${b}`);
const at = (spin, tilt) => anglesOf(positionFor(spin, tilt, [1, 2, 3], 5), [1, 2, 3]);

test('the named views are at the spin and tilt they should be', () => {
  const read = id => { const pose = presetPose(id, [0, 0, 0], 10); return anglesOf(pose.position, pose.target); };
  near(read('front').spin, 0); near(read('front').tilt, 0);
  near(read('right').spin, 90); near(read('back').spin, 180); near(read('left').spin, 270);
  near(read('top').tilt, 90); near(read('bottom').tilt, -90);
  near(read('iso').spin, 45); assert.ok(read('iso').tilt > 30 && read('iso').tilt < 36, 'isometric looks down about 35 degrees');
});

test('spin and tilt survive the round trip through a camera position', () => {
  for (const spin of [0, 30, 45, 90, 135, 180, 225, 270, 315, 359]) {
    for (const tilt of [0, 10, 35, 60, 89]) {
      const back = at(spin, tilt);
      near(back.spin, spin, 1e-7); near(back.tilt, tilt, 1e-7);
    }
  }
});

test('the camera is the asked distance from the target, whatever the angles', () => {
  for (const [spin, tilt] of [[0, 0], [45, 35], [200, 80]]) {
    const p = positionFor(spin, tilt, [1, 2, 3], 7);
    near(Math.hypot(p[0] - 1, p[1] - 2, p[2] - 3), 7);
  }
});

test('looking straight down has a tilt of 90 and any spin; the spin is then 0 rather than nonsense', () => {
  const top = anglesOf([0, 5, 0], [0, 0, 0]);
  near(top.tilt, 90); assert.equal(top.spin, 0);
});

test('angles fold into 0..360 and the shortest turn goes the short way round', () => {
  assert.equal(normaliseSpin(-45), 315); assert.equal(normaliseSpin(405), 45); assert.equal(normaliseSpin(360), 0);
  assert.equal(spinDelta(350, 10), 20); assert.equal(spinDelta(10, 350), -20); assert.equal(Math.abs(spinDelta(0, 180)), 180);
  assert.equal(clampTilt(-5), 0); assert.equal(clampTilt(95), 90);
});

test('a drag is pulled onto a stop only when it is close, and spin snaps round the circle', () => {
  assert.equal(snapTo(47, SPIN_STOPS, SNAP.spin, true), 45);
  assert.equal(snapTo(50, SPIN_STOPS, SNAP.spin, true), 50);
  assert.equal(snapTo(358, SPIN_STOPS, SNAP.spin, true), 0, 'near the Front from the other side');
  assert.equal(snapTo(33, TILT_STOPS, SNAP.tilt), 35);
  assert.equal(snapTo(40, TILT_STOPS, SNAP.tilt), 40);
  assert.equal(snapTo(89, TILT_STOPS, SNAP.tilt), 90);
});

test('arrow keys step to the next stop, going round for spin and stopping at the ends for tilt', () => {
  assert.equal(stepSpin(45, 1), 90); assert.equal(stepSpin(0, -1), 315); assert.equal(stepSpin(315, 1), 0);
  assert.equal(stepSpin(50, 1), 90, 'from between two stops it goes to the next one that way');
  assert.equal(stepSpin(50, -1), 45);
  assert.equal(stepStop(35, TILT_STOPS, 1), 60); assert.equal(stepStop(35, TILT_STOPS, -1), 0);
  assert.equal(stepStop(90, TILT_STOPS, 1), 90); assert.equal(stepStop(0, TILT_STOPS, -1), 0);
  assert.equal(stepStop(40, TILT_STOPS, 1), 60); assert.equal(stepStop(40, TILT_STOPS, -1), 35);
});

test('the tape shows the ticks around the notch, the corners taller, and larger spins to the left', () => {
  const ticks = tapeTicks(45, 80, 0.9);
  const forty5 = ticks.find(row => row.angle === 45);
  near(forty5.x, 0); assert.equal(forty5.corner, true);
  assert.equal(ticks.find(row => row.angle === 90).corner, false);
  assert.ok(ticks.find(row => row.angle === 90).x > 0, '90 is to the right of 45 on the tape (the tape moves left as spin grows)');
  assert.ok(ticks.every(row => Math.abs(row.x) <= 80));
  assert.deepEqual(tapeTicks(0, 80, 0.9).map(row => row.angle).sort((a, b) => a - b), [0, 45, 315]);
  assert.ok(tapeTicks(359, 80, 0.9).some(row => row.angle === 0 && row.x > 0), 'the tape rolls over from 359 to 0');
});

test('the tilt arc maps a pointer to an angle and back', () => {
  near(tiltFromPoint(100, 200, 200, 200), 0);          // straight left of the centre
  near(tiltFromPoint(200, 100, 200, 200), 90);         // straight above it
  near(tiltFromPoint(200 - 50 * Math.cos(Math.PI / 6), 200 - 50 * Math.sin(Math.PI / 6), 200, 200), 30, 1e-9);
  assert.equal(tiltFromPoint(300, 200, 200, 200), 90, 'past straight up it is clamped to straight up');
  assert.equal(tiltFromPoint(200, 300, 200, 200), 0, 'below it too');
  for (const tilt of [0, 35, 60, 90]) {
    const [x, y] = arcPoint(tilt, 200, 200, 52);
    near(tiltFromPoint(x, y, 200, 200), tilt, 1e-9);
  }
});

test('the view button counts the camera as isometric at the preset and at the control\'s own isometric stop', async () => {
  const { atIsometric } = await import('./src/viewAngles.js');
  assert.ok(atIsometric({ spin: 45, tilt: 32.5 }), 'the Isometric preset');
  assert.ok(atIsometric({ spin: 45, tilt: 35 }), 'the tilt stop that says isometric height');
  assert.ok(atIsometric({ spin: 44, tilt: 33.5 }));
  assert.ok(!atIsometric({ spin: 45, tilt: 60 }) && !atIsometric({ spin: 90, tilt: 35 }) && !atIsometric({ spin: 45, tilt: 20 }));
});

test('dragging the perspective number: up for more, flat below the smallest, never an angle between', () => {
  assert.equal(lensFromDrag(45, 0), 45);
  assert.equal(lensFromDrag(45, 25), 60); assert.equal(lensFromDrag(45, 500), LENS.max);
  assert.equal(lensFromDrag(45, 24), 60, 'pulled onto the stop'); assert.equal(lensFromDrag(45, 24, true), 59, 'Shift drags freely');
  assert.equal(lensFromDrag(45, -500), 0); assert.equal(lensFromDrag(0, 5), 0); assert.equal(lensFromDrag(0, 20), LENS.min);
  for (let up = -200; up < 200; up++) { const got = lensFromDrag(45, up); assert.ok(got === 0 || (got >= LENS.min && got <= LENS.max), `${up} px gave ${got}`); }
  assert.equal(lensLabel(0), 'Flat'); assert.equal(lensLabel(45), '45°');
});

test('the arrow keys step the perspective by 5 degrees, with flat at the bottom', () => {
  assert.equal(stepLens(0, 1), 20); assert.equal(stepLens(20, -1), 0); assert.equal(stepLens(0, -1), 0);
  assert.equal(stepLens(45, 1), 50); assert.equal(stepLens(47, 1), 50); assert.equal(stepLens(47, -1), 45); assert.equal(stepLens(90, 1), 95); assert.equal(stepLens(120, 1), 120);
});

test('the model keeps its size when the perspective changes', () => {
  const height = (angle, distance) => 2 * distance * Math.tan(angle * Math.PI / 360);
  for (const to of [20, 60, 90, 120]) near(height(to, 3 * lensDistance(45, to)), height(45, 3), 1e-12);
});

test('a wide angle does not bring the camera into the model, unless it was in it already', () => {
  const at120 = 2.4 * lensDistance(45, 120);
  assert.ok(at120 < 0.87, 'it would stand inside a cube of size 1 seen from a corner');
  assert.equal(standBack(at120, 120, 1), 1, 'it stops just outside');
  assert.equal(standBack(2.4, 45, 1), 2.4); assert.equal(standBack(2.4 * lensDistance(45, 20), 20, 1), 2.4 * lensDistance(45, 20));
  near(standBack(0.5 * lensDistance(45, 120), 120, 1), 0.5, 1e-12);   // zoomed in to 0.5 at the usual angle: it may come no nearer than that, and is not pushed out
});
