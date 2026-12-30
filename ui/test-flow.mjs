// Simulation > Flow: the sums behind the panel (src/simulation/flowModel.js) and its way into the app.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { filmEnd, flowBody, flowOverlay, flowVerdict, force, forces, pieces, pressure, speedText } from './src/simulation/flowModel.js';

const typed = { path: 'User Library/A/A.mt', where: 'inside', inlet: [0, 0, 0], outlets: [[1, 0, 0]], fluid: 'water', own: {}, amount: '6', unit: 'L/min', arrives: 'even', way: '+x', size: '' };
const near = (a, b) => assert.ok(Math.abs(a / b - 1) < 1e-9, `${a} is not ${b}`);

test('what is typed becomes SI units, and nothing is asked while something is missing', () => {
  near(flowBody(typed).flow, 1e-4);
  assert.equal(flowBody({ ...typed, unit: 'm/s' }).speed, 6);
  assert.equal(flowBody({ ...typed, unit: 'm/s' }).flow, undefined);
  for (const gap of [{ inlet: null }, { outlets: [] }, { amount: '' }, { amount: '-1' }, { path: '' }, { fluid: 'own', own: { density: '900', viscosity: '', celsius: '20' } }, { fluid: 'own', own: { density: '900', viscosity: '50', celsius: '' } }]) assert.equal(flowBody({ ...typed, ...gap }), null);
  near(flowBody({ ...typed, fluid: 'own', own: { density: '900', viscosity: '50', celsius: '40' } }).fluid.viscosity, 0.05);
  assert.deepEqual(flowBody({ ...typed, where: 'outside', way: '-z', size: '0.5' }), { source_path: typed.path, where: 'outside', fluid: 'water', speed: 6, way: [0, 0, -1], size: 0.0005 });
});

test('numbers read in the unit that suits their size', () => {
  assert.deepEqual([pressure(12.34), pressure(12345), pressure(250000)], ['12.3 Pa', '12.3 kPa', '2.5 bar']);
  assert.deepEqual([speedText(1.234), speedText(0.0021)], ['1.23 m/s', '2.1 mm/s']);
  assert.deepEqual([force(2), force(0.0012), force(4.3e-7)], ['2 N', '1.2 mN', '0.43 µN']);
  assert.equal(forces([0.00245, 3.02e-7, -0.00133]), '2.45, 0, -1.33 mN');   // one unit for all three
  assert.equal(forces([0, 0, 0]), '0, 0, 0 N');
  assert.match(flowVerdict({ where: 'inside', total_loss: 1500 }), /1\.5 kPa/);
  assert.match(flowVerdict({ where: 'outside', drag: 0.001, coefficient: 1.09 }), /1 mN.*1\.09/);
});

const track = [[0, 0, 0, 0.1, 0], [1, 0, 0, 0.1, 1], [2, 0, 0, 0.95, 2], [3, 0, 0, 0.95, 3]];
test('a streamline is cut where its colour changes, joined up, and stops at the played moment', () => {
  const rows = pieces(track, 1);
  assert.equal(rows.length, 2);
  assert.deepEqual(rows[1].points[0], rows[0].points.at(-1));
  assert.notEqual(rows[0].color, rows[1].color);
  assert.equal(pieces(track, 1, 1.5).length, 1);
  assert.equal(filmEnd([track, [[0, 0, 0, 1, 0], [1, 0, 0, 1, 9]]]), 9);
  assert.equal(filmEnd([]), 0);
});

test('the view shows the inner volume first, then the speed map and the lines, and the lines alone while it plays', () => {
  const openings = [{ name: 'inlet', at: [0, 0, 0] }, { name: 'outlet1', at: [3, 0, 0] }], inner = { positions: [], normals: [], indices: [] };
  const before = flowOverlay({ setup: { openings, inner }, inlet: [0, 0, 0], outlets: [[3, 0, 0]] });
  assert.deepEqual([before.glass, before.ghost], [true, true]);
  assert.equal(before.meshes[0], inner);
  const answer = { summary: { openings, top_speed: 1 }, tracks: [track], cut: { indices: [0, 1, 2] } };
  const after = flowOverlay({ answer, show: 'both', moment: null });
  assert.deepEqual([after.meshes.length, after.lines.length, after.markers.length, after.legend.max], [1, 2, 2, 1]);
  assert.equal(flowOverlay({ answer, show: 'map', moment: null }).lines.length, 0);
  assert.equal(flowOverlay({ answer, show: 'both', moment: 1 }).meshes.length, 0);
  assert.equal(flowOverlay({ inlet: null, outlets: [] }), null);
});

test('the buttons are in Simulation, Flow, and open the panel', () => {
  const tab = COMMAND_TABS.find(row => row.id === 'sim_flow');
  assert.deepEqual(tab.panels[0].commands.map(row => row.action), ['motion:flow-in', 'motion:flow-out']);
  assert.match(readFileSync('src/App.jsx', 'utf8'), /command === 'flow-in' \|\| command === 'flow-out' \? \{ where/);
});
