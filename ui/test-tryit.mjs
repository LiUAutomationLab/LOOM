import assert from 'node:assert/strict';
import test from 'node:test';
import { explodeShifts, groupsOf, jointMatrices, nameOf, sliderOf, tryHandles, tryPoses, within } from './src/tryit/tryModel.js';
import { apply } from './src/explodedViews.js';
import { COMMAND_TABS, WORKSPACES } from './src/commandMap.js';

const near = (a, b) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-9, `${a} is not ${b}`));
const cube = (id, part, x, y, z) => ({ id, part, box: [x - 0.1, y - 0.1, z - 0.1, x + 0.1, y + 0.1, z + 0.1] });
const bodies = [cube('b1', 'base', -1, 0, 0), cube('b2', 'base', -1, 1, 0), cube('s1', 'seat', 1, 0, 0), cube('s2', 'seat', 1, 1, 0)];
const height = { parameter: 'seatHeight', type: 'slide', unit: 'm', default: 0.47, axis: [0, 0, 1], pos: [0, 0, 0], ratio: 1, range: [-0.05, 0.05], parts: ['s1', 's2'], riders: [], parent: null };
const lean = { parameter: 'recline', type: 'hinge', unit: 'deg', default: 0, axis: [1, 0, 0], pos: [0, 0, 1], ratio: 1, range: [0, Math.PI / 2], parts: ['s2'], riders: [], parent: 'seatHeight' };

test('the slider takes sub-assemblies apart first, then their parts, and ends where it began', () => {
  assert.deepEqual([...groupsOf(bodies).keys()], ['base', 'seat']);
  assert.equal(explodeShifts(bodies, 0).size, 0);
  const half = explodeShifts(bodies, 0.5), all = explodeShifts(bodies, 1);
  near(half.get('b1'), half.get('b2'));                      // half way: a sub-assembly still in one piece
  assert.ok(half.get('b1')[0] < 0 && half.get('s1')[0] > 0);
  assert.ok(all.get('b1')[1] < 0 && all.get('b2')[1] > 0);   // then its own parts part
  assert.equal(tryPoses(bodies, [height], {}, 0), null);     // back together: no pose at all, so the view shows the model as built
});

test('parts with one middle do not stay inside each other', () => {
  const shifts = explodeShifts([cube('a', 'a', 0, 0, 0), cube('b', 'b', 0, 0, 0), cube('c', 'c', 0, 0, 0)], 1);
  assert.equal(new Set([...shifts.values()].map(String)).size, 3);
});

test('a joint carries the joints on it, and stops at its limits', () => {
  const matrices = jointMatrices([height, lean], { seatHeight: 0.05, recline: Math.PI / 2 });
  near(apply(matrices.get('s1'), [0, 0, 0]), [0, 0, 0.05]);
  near(apply(matrices.get('s2'), [0, 1, 1]), [0, 0, 2.05]);     // turned a quarter about x through z = 1, then lifted
  assert.equal(matrices.has('b1'), false);
  assert.equal(within(height, 9), 0.05);
  assert.equal(within(lean, -1), 0);
});

test('a coupled part turns with its joint and on its own as well', () => {
  const pedal = { ...lean, parts: ['s1', 's2'], parent: null, riders: [{ parts: ['s2'], type: 'hinge', axis: [-1, 0, 0], pos: [0, 1, 1], ratio: 1 }] };
  near(apply(jointMatrices([pedal], { recline: Math.PI / 2 }).get('s2'), [0, 1, 2]), [0, 0, 3]);   // its middle goes round, and it stays level
  assert.deepEqual(tryHandles([pedal], {})[0].meshes, ['s1']);
});

test('a part is dragged by the joint nearest to it, where the joint stands now', () => {
  const handles = tryHandles([height, lean], { seatHeight: 0.05 });
  assert.deepEqual(handles.map(handle => handle.parameter), ['recline', 'seatHeight']);
  near(handles[0].point, [0, 0, 1.05]);
  near(handles[0].axis, [1, 0, 0]);
  assert.ok(handles.every(handle => handle.live));
});

test('sliders read in the units of the parameter', () => {
  const row = sliderOf(height, 0.01);
  assert.deepEqual([row.min, row.max, row.value, row.unit], [420, 520, 480, 'mm']);
  near([row.offsetOf(500)], [0.03]);
  assert.deepEqual([sliderOf(lean, 0).max, sliderOf(lean, 0).unit], [90, '°']);
  assert.equal(nameOf('seatHeight'), 'Seat height');
});

test('Moving by hand is the first group of Kinematics, the first tab of Simulation, and no button opens a model', () => {
  assert.deepEqual(WORKSPACES.find(space => space.id === 'simulation').tabs, ['sim_kinematics', 'sim_motion']);
  const motion = COMMAND_TABS.find(tab => tab.id === 'sim_kinematics').panels, dynamics = COMMAND_TABS.find(tab => tab.id === 'sim_motion');
  assert.deepEqual(motion.map(panel => panel.label), ['By hand', 'Over time', 'Interference']);
  assert.deepEqual([dynamics.label, ...dynamics.panels.map(panel => panel.label)], ['Dynamics', 'Study', 'Forces', 'Flight']);
  assert.equal(dynamics.panels[0].commands.find(command => command.label === 'Motor').action, 'motion:motors');   // a motor run works in the panel
  const labels = COMMAND_TABS.filter(tab => ['sim_statics', 'an_thermal', 'sim_kinematics', 'sim_motion'].includes(tab.id)).flatMap(tab => tab.panels).flatMap(panel => panel.commands).map(command => command.label);
  assert.deepEqual(['Nonlinear', 'Impact', 'Flow'].filter(label => labels.includes(label)), []);   // hidden until they work
  assert.deepEqual(motion[0].commands.map(command => command.action), ['motion:try:explode', 'motion:try:move', 'motion:try:reset']);
  assert.ok(!COMMAND_TABS.some(tab => tab.id.startsWith('sim_') && tab.panels.some(panel => panel.commands.some(command => /example/.test(command.action || '')))));
});
