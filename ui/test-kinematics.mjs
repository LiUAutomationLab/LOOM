// Simulation > Kinematics: the sums behind the panel (src/motion/kinematicsModel.js) and its way into the app.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { fromStudy, graphsOf, kinematicsRequest, momentAt, motionParams, normalsOf, overlayOf, plotPaths, posesOf, rangeOf, volumeText } from './src/motion/kinematicsModel.js';

const smooth = { motion: 'smooth', parameter: 'crank', from: '0', to: '90', duration: '2', frames: '49', follow: 'joint', steps: '13', tracks: [] };

test('the motion goes from stop to stop, or a quarter turn or 20 mm where a joint has no stops', () => {
  assert.deepEqual(rangeOf({ value: 10, unit: 'deg', low: -30, high: 45 }), { from: '-30', to: '45' });
  assert.deepEqual(rangeOf({ value: 10, unit: 'deg', low: null, high: null }), { from: '10', to: '100' });
  assert.deepEqual(rangeOf({ value: -25, unit: 'deg', low: -360, high: 360 }), { from: '-25', to: '335' });
  assert.deepEqual(rangeOf({ value: 5, unit: 'mm', low: null, high: null }), { from: '5', to: '25' });
});

test('settings that cannot run say why, and the others are sent as numbers', () => {
  assert.deepEqual(motionParams(smooth), { motion: 'smooth', parameter: 'crank', from: 0, to: 90, duration: 2, frames: 49 });
  for (const wrong of [{ from: '' }, { to: '0' }, { duration: '0' }, { frames: '6' }, { frames: '12.5' }, { parameter: '' }]) assert.ok(motionParams({ ...smooth, ...wrong }).error, JSON.stringify(wrong));
  assert.ok(motionParams({ ...smooth, motion: 'timeline' }).error);
  assert.deepEqual(motionParams({ ...smooth, motion: 'timeline', tracks: [{ parameter: 'crank', text: '1: 0, 13: 90' }] }).tracks, [{ parameter: 'crank', keys: [{ step: 1, value: 0 }, { step: 13, value: 90 }] }]);
});

test('each tool asks for its pick, and sends it', () => {
  const pick = { body: 'arm', point: [1, 2, 3] };
  assert.equal(kinematicsRequest('graphs', smooth, null).mode, 'graphs');
  assert.ok(kinematicsRequest('path', smooth, null).error); assert.ok(kinematicsRequest('swept', smooth, null).error);
  assert.deepEqual(kinematicsRequest('path', smooth, pick).params.follow, [{ point: { mesh: 'arm', at: [1, 2, 3] } }]);
  assert.deepEqual(kinematicsRequest('graphs', { ...smooth, follow: 'part' }, pick).params.follow, [{ part: 'arm' }]);
  assert.equal(kinematicsRequest('swept', smooth, pick).params.part, 'arm');
});

test('the picture at a time: the frame there, each part with its move', () => {
  const quarter = [[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0]], play = { time: [0, 1, 2], at: [0, 1, 0], frames: [{ text: 'a', ok: true, moves: [] }, { text: 'b', ok: true, moves: [{ parts: ['p', 'q'], matrix: quarter }] }] };
  assert.equal(momentAt(play, 0.9).frame.text, 'b'); assert.equal(momentAt(play, 2).frame.text, 'a'); assert.equal(momentAt(null, 0), null);
  assert.equal(posesOf(play.frames[0]), null);
  const poses = posesOf(play.frames[1]);
  assert.deepEqual(Object.keys(poses), ['p', 'q']); assert.ok(Math.abs(poses.p.angle - Math.PI / 2) < 1e-9);
});

test('graphs: a point in mm with three lines, gaps left open, rounding shown as zero', () => {
  const point = { kind: 'point', unit: 'm', position: [[0, 0, 0], null, [0.01, 0, 0]], speed: [0, null, 0.02], acceleration: [1e-6, null, 0], noise: { speed: 1e-4, acceleration: 1e-3 } };
  const [position, speed, acceleration] = graphsOf(point);
  assert.deepEqual(position.lines.map(line => line.name), ['x', 'y', 'z']); assert.deepEqual(position.lines[0].values, [0, null, 10]);
  assert.deepEqual([speed.unit, speed.peak, acceleration.unit, acceleration.peak], ['mm/s', 20, 'mm/s²', 0]);
  assert.equal((plotPaths(position, 100, 50).paths[0].match(/M/g) || []).length, 2);
  assert.equal(volumeText(2.5e-6), '2.5 cm³');
});

test('the 3D view gets the path as a line, or the swept space see-through with a mark at a hit', () => {
  assert.equal(overlayOf({ mode: 'graphs', followed: [{ kind: 'joint' }] }), null);
  assert.equal(overlayOf({ mode: 'graphs', followed: [{ path: [[0, 0, 0], [1, 0, 0]] }] }).lines[0].points.length, 2);
  const swept = overlayOf({ mode: 'swept', surface: { positions: [0, 0, 0, 1, 0, 0, 0, 1, 0], indices: [0, 1, 2] }, hits: [{ part: 'post', at: [0, 0, 0] }, { part: 'x', at: null }] });
  assert.equal(swept.glass, true); assert.equal(swept.markers.length, 1);
  assert.deepEqual(normalsOf([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2]).slice(0, 3), [0, 0, 1]);
});

test('a saved study opens with the settings it was run with; a drop is not one of these', () => {
  const asked = kinematicsRequest('graphs', { ...smooth, follow: 'point' }, { body: 'arm', point: [1, 2, 3] });
  const back = fromStudy({ values: { kind: 'graphs' }, data: { params: asked.params } });
  assert.deepEqual(kinematicsRequest(back.tool, back.set, back.pick), asked);
  const line = kinematicsRequest('swept', { ...smooth, motion: 'timeline', tracks: [{ parameter: 'crank', text: '1: 0, 13: 90' }] }, { body: 'arm' });
  const again = fromStudy({ values: { kind: 'swept' }, data: { params: line.params } });
  assert.deepEqual(kinematicsRequest(again.tool, again.set, again.pick), line);
  assert.equal(fromStudy({ values: { kind: 'drop' }, data: {} }), null);
});

test('the three tools are in Kinematics and open the panel', () => {
  const group = COMMAND_TABS.find(tab => tab.id === 'sim_kinematics').panels.find(panel => panel.label === 'Over time');
  assert.deepEqual(group.commands.map(command => command.action), ['motion:graphs', 'motion:path', 'motion:swept']);
  assert.match(readFileSync('src/App.jsx', 'utf8'), /\['graphs', 'path', 'swept'\]\.includes\(command\)\) \{ setKinematics/);
});
