import assert from 'node:assert/strict';
import test from 'node:test';
import { flightPath, flightPoint, flightPoses, loopTime, plotScale, sampleAt } from './src/flight/flightPose.js';
import { COMMAND_TABS, WORKSPACES, workspaceOf } from './src/commandMap.js';

// [time, distance, height, pitch_deg, speed, alpha_deg]
const samples = [[0, 0, 1.6, 5, 6, 0], [0.5, 3, 1.4, -10, 5, 6], [1, 5, 0, -20, 4.5, 8]];
const plane = { centre_of_mass_m: [0.157, 0, -0.001], bodies: ['geometry_mt_outputs.wingLeft', 'geometry_mt_outputs.keel'] };

test('sample at a time: blended between neighbours, held at the ends', () => {
  assert.deepEqual(sampleAt(samples, -1), samples[0]);
  assert.deepEqual(sampleAt(samples, 9), samples[2]);
  assert.deepEqual(sampleAt(samples, 0.25), [0.25, 1.5, 1.5, -2.5, 5.5, 3]);
  assert.equal(sampleAt([], 1), null);
});

test('poses: every body turns nose-up about the centre of mass and is lifted to the launch height', () => {
  const poses = flightPoses(plane, samples[0], 1.6);
  assert.deepEqual(Object.keys(poses), plane.bodies);
  const pose = poses[plane.bodies[0]];
  assert.deepEqual(pose.pivot, plane.centre_of_mass_m);
  assert.deepEqual(pose.axis, [0, 1, 0]);
  assert.ok(Math.abs(pose.angle + 5 * Math.PI / 180) < 1e-12);   // nose up is a negative turn about +Y (X towards Z)
  assert.ok(pose.move[0] === 0 && Math.abs(pose.move[2] - 1.601) < 1e-12);   // lifted so the centre of mass is 1.6 m above the ground
  const landed = flightPoses(plane, samples[2], 1.6)[plane.bodies[1]].move;
  assert.ok(landed[0] === 5 && landed[1] === 0 && Math.abs(landed[2] - 0.001) < 1e-12);
  assert.equal(flightPoses(null, samples[0], 1.6), null);
});

test('path: the centre of mass through the scene, and the ground from under the throw to the landing', () => {
  const { path, ground } = flightPath(plane, samples, 1.6);
  assert.ok(Math.abs(path[0][2] - 1.6) < 1e-12 && path[0][0] === 0.157);   // the flight starts at the launch height above the ground
  assert.deepEqual(path[2], flightPoint(plane, samples[2], 1.6));
  assert.ok(Math.abs(path[2][0] - 5.157) < 1e-12);
  assert.ok(Math.abs(path[2][2]) < 1e-12);
  assert.equal(ground.length, 4);
  assert.ok(ground.slice(1).every(point => point[2] === 0));
  assert.ok(Math.abs(ground[2][0] - 5.157) < 1e-12);
});

test('plot: one scale both ways, everything inside the frame, the ground at the bottom', () => {
  const scale = plotScale(samples, 276, 96);
  assert.ok(Math.abs((scale.x(5) - scale.x(0)) / 5 - (scale.z(0) - scale.z(1))) < 1e-9);
  for (const [, x, z] of samples) { assert.ok(scale.x(x) >= 10 - 1e-9 && scale.x(x) <= 266 + 1e-9); assert.ok(scale.z(z) >= 10 - 1e-9 && scale.z(z) <= 86 + 1e-9); }
  assert.equal(scale.z(0), 86);
});

test('loop clock: the flight in real time, a second on the ground, then again', () => {
  assert.equal(loopTime(500, 2), 0.5);
  assert.equal(loopTime(2500, 2), 2);
  assert.ok(Math.abs(loopTime(3200, 2) - 0.2) < 1e-9);
});

test('ribbon: Flight is a Simulation tab whose commands all do something or say they are planned', () => {
  const tab = COMMAND_TABS.find(item => item.id === 'sim_flight');
  assert.ok(tab);
  assert.equal(workspaceOf('sim_flight'), 'simulation');
  assert.deepEqual(WORKSPACES.find(item => item.id === 'simulation').tabs.slice(0, 2), ['sim_statics', 'sim_flight']);
  const commands = tab.panels.flatMap(panel => panel.commands);
  assert.ok(commands.every(command => command.tip && (command.action || command.planned)));
  assert.ok(commands.some(command => command.action === 'flight:play') && commands.some(command => command.action === 'flight:example'));
});
