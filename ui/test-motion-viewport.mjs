// Assemble > Motion in the 3D view (ui/src/motionViewport.js): contact markers, study scrubbing, trace, reach target pick and dragging a part to drive
// its joint. Run: node test-motion-viewport.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { contactMarkers, dragPoses, dragTo, framePoses, handleFor, poseFromMatrix, reachTarget, scrubFrame, startDrag, tracePath, unwrap, valueText } from './src/motionViewport.js';

const near = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} is not ${b}`);
const nearAll = (a, b, eps = 1e-9) => a.forEach((v, i) => near(v, b[i], eps));
const c = Math.cos(Math.PI / 2), s = Math.sin(Math.PI / 2);
const QUARTER_Z = [[c, -s, 0, 0.1], [s, c, 0, -0.1], [0, 0, 1, 0]];   // 90 deg about Z through (100, 0, 0) mm: x -> R x + (0.1, -0.1, 0)

// the 3D view's pose applied to a point: turn about axis through pivot, then move (as ThreeWireframe's applyPoses does)
function applyPose(pose, p) {
  const [ax, ay, az] = pose.axis, k = Math.hypot(ax, ay, az), [x, y, z] = [ax / k, ay / k, az / k], ca = Math.cos(pose.angle), sa = Math.sin(pose.angle);
  const v = p.map((value, i) => value - pose.pivot[i]), d = x * v[0] + y * v[1] + z * v[2];
  const crossed = [y * v[2] - z * v[1], z * v[0] - x * v[2], x * v[1] - y * v[0]];
  return [0, 1, 2].map(i => v[i] * ca + crossed[i] * sa + [x, y, z][i] * d * (1 - ca) + pose.pivot[i] + pose.move[i]);
}

test('a study frame pose (a 3 x 4 rigid move) becomes the same move as a view pose', () => {
  const pose = poseFromMatrix(QUARTER_Z);
  near(pose.angle, Math.PI / 2);
  nearAll(pose.axis, [0, 0, 1]);
  nearAll(applyPose(pose, [0.14, 0, 0.01]), [0.1, 0.04, 0.01]);
  const half = poseFromMatrix([[-1, 0, 0, 0], [0, -1, 0, 0], [0, 0, 1, 0]]);   // half a turn: no skew part, the axis comes from R + I
  near(half.angle, Math.PI);
  nearAll(half.axis.map(Math.abs), [0, 0, 1]);
  assert.equal(framePoses({ poses: {} }), null);
  assert.deepEqual(Object.keys(framePoses({ poses: { arm: QUARTER_Z } })), ['arm']);
});

test('contacts become markers where the parts meet: red for an overlap, amber for a touch', () => {
  const markers = contactMarkers([{ a: 'arm', b: 'post', state: 'overlap', at: [0.07, 0.03, 0.01] }, { a: 'arm', b: 'base', state: 'touch', at: [0, 0, 0] }, { a: 'x', b: 'y', state: 'touch' }]);
  assert.equal(markers.length, 2);                                     // a row without a place has no marker
  assert.deepEqual(markers.map(m => m.color), ['#e5484d', '#f5a623']);
  assert.equal(markers[0].label, 'arm runs into post');
});

test('the scrub slider steps through the frames: the poses and contacts of that frame, and a frame that did not build shows the model as drawn', () => {
  const study = { parameter: 'crank', frames: [
    { text: '0 deg', ok: true, poses: {}, contacts: [] },
    { text: '45 deg', ok: true, poses: { arm: QUARTER_Z }, contacts: [{ a: 'arm', b: 'post', state: 'overlap', at: [0.07, 0.03, 0.01] }] },
    { text: '90 deg', ok: false, error: 'hinge angle 90 deg is outside its limits' }] };
  assert.equal(scrubFrame(study, 0).poses, null);
  const second = scrubFrame(study, 1);
  assert.deepEqual(Object.keys(second.poses), ['arm']);
  assert.equal(second.contacts.length, 1);
  assert.equal(second.label, 'crank = 45 deg: 1 pair run into each other');
  const third = scrubFrame(study, 7);                                  // past the end: the last frame
  assert.equal(third.index, 2);
  assert.equal(third.poses, null);
  assert.match(third.label, /does not build \(hinge angle 90 deg/);
  assert.equal(scrubFrame({ frames: [] }, 0), null);
});

test('the trace is drawn through the points motion.trace measured', () => {
  assert.deepEqual(tracePath({ path: [{ value: 0, point: [0.14, 0, 0.01] }, { value: 90, point: [0.1, 0.04, 0.01] }] }), [[0.14, 0, 0.01], [0.1, 0.04, 0.01]]);
  assert.deepEqual(tracePath(null), []);
});

test('a point picked in the view fills the reach target in millimetres', () => {
  assert.deepEqual(reachTarget({ kind: 'face', point: [0.1, -0.0405, 0.02] }), { x: '100', y: '-40.5', z: '20' });
  assert.equal(reachTarget({ point: [1, 2] }), null);
  assert.equal(reachTarget(null), null);
});

const CRANK = { parameter: 'crank', unit: 'deg', value: 0, min: -90, max: 90, kind: 'revolute', meshes: ['arm'], axis: [0, 0, 1], point: [0.1, 0, 0], rate: Math.PI / 180 };
const LIFT = { parameter: 'lift', unit: 'mm', value: 5, min: 0, max: 50, kind: 'slider', meshes: ['arm'], axis: [0, 0, 1], point: null, rate: 0.001 };

test('dragging a hinged part turns its joint by the angle the pointer goes round the axis, within the stops', () => {
  assert.equal(handleFor([CRANK], 'arm'), CRANK);
  assert.equal(handleFor([CRANK], 'post'), null);
  const grabbed = startDrag(CRANK, [0.14, 0, 0.01]);
  const down = (x, y) => dragTo(grabbed, [x, y, 1], [0, 0, -1]);      // looking straight down the Z axis
  near(down(0.1, 0.04).value, 90);                                     // a quarter turn round the anchor
  near(down(0.1 + 0.04 * Math.cos(Math.PI / 6), 0.04 * Math.sin(Math.PI / 6)).value, 30);
  near(down(0.1, -0.04).value, -90);
  near(down(0.06, 0.001).value, 90);                                   // past the stop: held at 90 deg
  assert.equal(valueText(down(0.1 + 0.04 * Math.cos(Math.PI / 6), 0.04 * Math.sin(Math.PI / 6)).value, 'deg'), '30 deg');
  const pose = dragPoses(CRANK, 0, 90).arm;
  nearAll(applyPose(pose, [0.14, 0, 0.01]), [0.1, 0.04, 0.01]);       // the picture turns the part as the rebuild will
  assert.equal(dragTo(grabbed, [0, 0, 1], [1, 0, 0]), grabbed);        // a ray along the turning plane says nothing: the drag stays
});

test('a turn keeps counting past half a turn instead of jumping back', () => {
  near(unwrap(3.0, -3.0), -3.0 + 2 * Math.PI);
  near(unwrap(0.1, 0.2), 0.2);
});

test('dragging a slider part moves its joint by the pointer travel along the axis, within the stops', () => {
  const grabbed = startDrag(LIFT, [0.12, 0.02, 0.02]);
  const side = z => dragTo(grabbed, [0.12, -1, z], [0, 1, 0]);         // looking along +Y at the part
  near(side(0.03).value, 15, 1e-6);                                    // 10 mm up from 5 mm
  near(side(0.0).value, 0, 1e-6);                                      // below the stop: held at 0 mm
  near(side(0.2).value, 50, 1e-6);
  nearAll(dragPoses(LIFT, 5, 15).arm.move, [0, 0, 0.01]);
});
