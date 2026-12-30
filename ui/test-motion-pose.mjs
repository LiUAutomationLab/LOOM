import assert from 'node:assert/strict';
import test from 'node:test';
import { dropScene, loopTime, motionPoses, poseOf, sampleAt, torquePlot } from './src/motion/motionPose.js';
import { WORKSPACES } from './src/commandMap.js';

const c = Math.cos(Math.PI / 4), s = Math.sin(Math.PI / 4);   // a quarter turn about +Z is [cos 45, 0, 0, sin 45]
const run = {
  bodies: [{ name: 'base', parts: ['m0', 'm1'] }, { name: 'q2', parts: ['m2'] }],
  samples: [[0, [[1, 0, 0, 0, 0, 0, 0], [1, 0, 0, 0, 0, 0, 0]]], [1, [[1, 0, 0, 0, 0, 0, -0.2], [c, 0, 0, s, 1, 0, 0]]]],
  torques: [[0, 0, { q2: 0 }, { q2: 1 }], [1, 0.5, { q2: -4 }, { q2: 2 }]],
  path: [[0, 0, 0.5], [0.2, 0, 0.3]], floor_z: -0.02,
};

test('a body pose: turn about an axis through the origin, then move', () => {
  const pose = poseOf([c, 0, 0, s, 1, 2, 3]);
  assert.deepEqual(pose.pivot, [0, 0, 0]);
  assert.ok(Math.abs(pose.angle - Math.PI / 2) < 1e-12);
  assert.ok(Math.abs(pose.axis[2] - 1) < 1e-12 && pose.axis[0] === 0);
  assert.deepEqual(pose.move, [1, 2, 3]);
  assert.equal(poseOf([1, 0, 0, 0, 0, 0, 0]).angle, 0);   // no turn: any axis will do
});

test('samples blend between neighbours: positions straight, turns the short way round', () => {
  const half = sampleAt(run.samples, 0.5);
  assert.equal(half[0], 0.5);
  assert.ok(Math.abs(half[1][0][6] + 0.1) < 1e-12);
  assert.ok(Math.abs(poseOf(half[1][1]).angle - Math.PI / 4) < 1e-9);   // halfway through a quarter turn
  assert.deepEqual(sampleAt(run.samples, 9), run.samples[1]);
  assert.equal(sampleAt([], 1), null);
});

test('every part of a body gets that body\'s pose', () => {
  const poses = motionPoses(run, run.samples[1]);
  assert.deepEqual(Object.keys(poses).sort(), ['m0', 'm1', 'm2']);
  assert.equal(poses.m0, poses.m1);
  assert.deepEqual(poses.m0.move, [0, 0, -0.2]);
  assert.equal(motionPoses(null, run.samples[0]), null);
});

test('a drop draws its path and a square of floor at the floor level', () => {
  const scene = dropScene(run);
  assert.equal(scene.path, run.path);
  assert.equal(scene.ground.length, 5);
  assert.ok(scene.ground.every(point => point[2] === -0.02));
  assert.equal(dropScene({ path: [] }), null);
});

test('the load plot scales both curves to the largest load', () => {
  const plot = torquePlot(run, 'q2', 200, 100);
  assert.equal(plot.top, 4);
  assert.equal(plot.moving.split(' ').length, 2);
  assert.equal(plot.y(4), 8);   // the largest load touches the padding line
  assert.equal(torquePlot({ torques: [] }, 'q2', 200, 100), null);
  assert.equal(loopTime(2500, 2), 2);   // held at the end for a second before playing again
  assert.equal(loopTime(3500, 2), 0.5);
});

test('Simulation has the tabs Kinematics and Dynamics', () => {
  assert.deepEqual(WORKSPACES.find(space => space.id === 'simulation').tabs, ['sim_kinematics', 'sim_motion', 'sim_flow']);
});
