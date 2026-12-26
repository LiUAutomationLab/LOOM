// Simulation > Dynamics > Joint forces: the sums behind the panel (src/motion/dynamicsModel.js) and its way into the app.
import test from 'node:test';
import assert from 'node:assert/strict';
import { boltForce, boltText, facesOverlay, frictionOf, meetText, threadKey, pairText, stressRequest, three } from './src/motion/jointStressModel.js';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS } from './src/commandMap.js';
import { EMPTY, dynamicsRequest, fromStudy, graphsOf, nearest, newRow, sceneOf, unitNames } from './src/motion/dynamicsModel.js';
import { plotPaths } from './src/motion/kinematicsModel.js';

const joints = [{ name: 'crank', type: 'revolute' }, { name: 'slide', type: 'slider' }], pick = (body, ...point) => ({ body, point });
const full = { ...EMPTY, duration: '1,5', gravity: false,
  motors: [{ joint: 'crank', speed: '60', limit: '' }, { joint: 'slide', speed: '20', limit: '5' }],
  loads: [{ pick: pick('arm', 1, 2, 3), kind: 'force', frame: 'part', vector: ['', '-10', ''], from: '0.2', to: '0.5' }],
  springs: [{ a: pick('arm', 0, 0, 0), b: pick('post', 0, 0, 1), stiffness: '2', damping: '', length: '80' }],
  joints: [{ joint: 'crank', stiffness: '1', damping: '', friction: '0.5', rest: '90' }] };

test('the settings go to the server in metres, newtons and radians, and an empty field is zero', () => {
  const { mode, params } = dynamicsRequest(full, joints);
  assert.equal(mode, 'forces'); assert.equal(params.duration, 1.5); assert.equal(params.gravity, false);
  assert.ok(Math.abs(params.motors[0].speed - 2 * Math.PI) < 1e-9); assert.equal('limit' in params.motors[0], false);
  assert.deepEqual(params.motors[1], { joint: 'slide', speed: 0.02, limit: 5 });
  assert.deepEqual(params.loads[0], { mesh: 'arm', at: [1, 2, 3], kind: 'force', frame: 'part', vector: [0, -10, 0], from: 0.2, to: 0.5 });
  assert.deepEqual(params.springs[0], { a: { mesh: 'arm', at: [0, 0, 0] }, b: { mesh: 'post', at: [0, 0, 1] }, stiffness: 2000, damping: 0, length: 0.08 });
  assert.equal(params.joints[0].damping, 0); assert.equal(params.joints[0].friction, 0.5);
  assert.ok(Math.abs(params.joints[0].stiffness * params.joints[0].rest - 90) < 1e-6);      // 1 N m for each degree, 90 degrees away
  assert.deepEqual(dynamicsRequest(EMPTY, joints).params, { duration: 2, gravity: true, contact: false, motors: [], loads: [], springs: [], joints: [] });
  assert.equal('length' in dynamicsRequest({ ...EMPTY, springs: [{ ...full.springs[0], length: '' }] }, joints).params.springs[0], false);
});

test('settings that cannot run say why', () => {
  const wrong = [{ duration: '0' }, { motors: [newRow.motors('crank')] }, { motors: [{ joint: 'gone', speed: '1' }] }, { loads: [newRow.loads()] }, { loads: [{ ...full.loads[0], vector: ['', '', ''] }] },
    { loads: [{ ...full.loads[0], to: '0.1' }] }, { springs: [newRow.springs()] }, { springs: [{ ...full.springs[0], stiffness: '' }] }, { joints: [{ joint: 'crank', friction: '-1' }] }];
  for (const more of wrong) assert.ok(dynamicsRequest({ ...EMPTY, ...more }, joints).error, JSON.stringify(more));
});

test('a saved study opens with its loads, springs and motors, and runs the same', () => {
  const { params } = dynamicsRequest(full, joints);
  const back = fromStudy({ values: { kind: 'forces' }, data: { params, result: { rows: [{ joint: 'crank', type: 'revolute' }, { joint: 'slide', type: 'slider' }] } } });
  const again = dynamicsRequest(back, joints).params, near = (a, b) => (typeof a === 'number' ? assert.ok(Math.abs(a - b) <= 1e-7 * Math.max(1, Math.abs(a)), `${a} ${b}`)
    : a && typeof a === 'object' ? (assert.deepEqual(Object.keys(a), Object.keys(b)), Object.keys(a).forEach(key => near(a[key], b[key]))) : assert.equal(a, b));
  near(params, again);
  assert.equal(fromStudy({ values: { kind: 'graphs' }, data: { params } }), null);
});

test('the graphs of a joint, in the directions of the world or its own, and the motor on it', () => {
  const result = { time: [0, 0.1, 1], rows: [{ joint: 'crank', force: [[0, 0, 1], [0, 0, 5], [0, 0, 2]], force_joint: [[1, 0, 0], [5, 0, 0], [2, 0, 0]], torque: [[0, 0, 0], [0, 0, 0], [0, 0, 0]], torque_joint: [[0, 0, 0], [0, 0, 0], [0, 0, 0]] },
    { joint: 'ring', force: [[1, 0, 0], [1, 0, 0], [1, 0, 0]], force_joint: [[1, 0, 0], [1, 0, 0], [1, 0, 0]], torque: null }], motors: [{ joint: 'crank', type: 'revolute', torque: [1, -3, 2], power: [2, -6, 4] }] };
  const graphs = graphsOf(result, 'crank');
  assert.deepEqual(graphs.map(graph => graph.key), ['force', 'torque', 'motor', 'power']);
  assert.deepEqual([graphs[0].peak, graphs[2].peak], [5, 3]); assert.deepEqual(graphs[0].lines[2].values, [1, 5, 2]);
  assert.equal(graphsOf(result, 'crank', 'joint')[0].lines[0].name, 'along'); assert.deepEqual(graphsOf(result, 'ring').map(graph => graph.key), ['force']);
  assert.equal(nearest(result.time, 0.2), 1); assert.equal(nearest(result.time, 0.9), 2);
  assert.match(plotPaths(graphs[0], 112, 50, 6, result.time).paths[0], /L16\.0 /);      // a tenth of the time is a tenth of the width
  assert.equal(unitNames('slider').stiffness, 'N/mm');
});

test('picks are shown on the model, and nothing is shown without one', () => {
  assert.equal(sceneOf(EMPTY), null);
  const scene = sceneOf(full, 1);
  assert.equal(scene.markers.length, 3); assert.deepEqual(scene.lines[0].points, [[1, 2, 3], [1, 1, 3]]);
});

test('the buttons are in Dynamics and open the panel', () => {
  const group = COMMAND_TABS.find(tab => tab.id === 'sim_motion').panels.find(panel => panel.label === 'Forces');
  assert.deepEqual(group.commands.map(command => command.action), ['motion:forces', 'motion:loads', 'motion:springs']);
  assert.match(readFileSync('src/App.jsx', 'utf8'), /\['forces', 'loads', 'springs'\]\.includes\(command\)\) \{ setDynamics/);
});

test('Send to Solid stress: the moment is left out for the largest force, and the faces are drawn with the picked one marked', () => {
  assert.deepEqual(stressRequest('a.mt', 'rod', null, {}), { path: 'a.mt', part: 'rod', faces: {} });
  assert.equal(stressRequest('a.mt', 'rod', 0, {}).time, 0);
  const picture = { positions: [0, 0, 0, 1, 0, 0, 0, 1, 0], normals: [0, 0, 1, 0, 0, 1, 0, 0, 1], indices: [0, 1, 2] };
  const setup = { part: 'rod', forces: [{ name: 'pin', face: { at: [0, 0, 0], picture } }, { name: 'end', face: { at: [1, 0, 0], picture } }, { name: 'slide', face: null }] };
  const overlay = facesOverlay(setup, 'end');
  assert.deepEqual(overlay.meshes.map(mesh => mesh.values), [[0, 0, 0], [1, 1, 1]]); assert.deepEqual(overlay.markers.map(marker => marker.label), ['pin', 'end']);
  assert.equal(facesOverlay(null), null); assert.deepEqual([three(1234.5), three(0), three(0.012345)], ['1230', '0', '0.0123']);
});

test('the stress section says every reason the server gives, in Swedish too', () => {
  const words = readFileSync('src/i18n/sv/ui.js', 'utf8'), server = readFileSync('../mtstudio/motion/part_loads.py', 'utf8');
  const reasons = [...server.matchAll(/face_of\([^)]*?, '([^']+)'\)|'why': '([^']+)'/g)].map(m => m[1] || m[2]);
  assert.ok(reasons.length >= 4, reasons.join());
  for (const reason of new Set(reasons.filter(reason => !/[.]$/.test(reason)))) assert.ok(words.includes(`"${reason}":`), reason);
});

test('a bolt goes with what was typed: a force, or a torque with a diameter and K, and nothing is filled in', () => {
  const sent = bolts => stressRequest('p', 'a', 0, {}, [], {}, bolts).bolts;
  assert.deepEqual(sent({ s: { force: '1200,5' } }), [{ part: 's', force: 1200.5 }]);
  assert.deepEqual(sent({ s: { torqued: true, torque: '10', diameter: '8', k: '0.2' } }), [{ part: 's', torque: 10, diameter: 8, k: 0.2 }]);
  assert.equal(boltForce({ torqued: true, torque: '10', diameter: '8', k: '0,2' }), 6250);
  assert.equal(boltForce({ torqued: true, torque: '10', diameter: '8', k: '' }), null); assert.equal(boltForce({}), null); assert.equal(boltForce({ force: '0' }), null);
  assert.equal(sent({}), undefined);
  assert.equal(boltText({ tightened_n: 9999.8, stress_mpa: 198.94, bending_mpa: 0.12 }), '10000 N after tightening, average shank stress 199 MPa, bending 0.12 MPa');
});

test('a thread goes only when it is confirmed and its screw is marked, and an open one says what to do', () => {
  const row = { screw: 's', hole: 'h', labels: ['Screw', 'Plate'], mm3: 22, screw_mm: 4, hole_mm: 3.3, length_mm: 5.5 }, threads = { [threadKey(row)]: { screw: 's', hole: 'h' } };
  assert.deepEqual(stressRequest('p', 'a', 0, {}, [], {}, { s: { force: '100' } }, threads).threads, [{ screw: 's', hole: 'h' }]);
  assert.equal('threads' in stressRequest('p', 'a', 0, {}, [], {}, {}, threads), false);
  assert.match(meetText({ stopped: 'x', threads: [row] }), /Screw in Plate.*confirm its thread/); assert.equal(meetText({ stopped: '', threads: [{ ...row, confirmed: true }] }), '');
});

test('a pair set to contact goes with the friction value that was typed, and says what it does', () => {
  const pairs = { 'a|b': { a: 'a', b: 'b', friction: '0,15' }, 'b|c': { a: 'b', b: 'c', friction: '0' } };
  assert.deepEqual(stressRequest('p', 'a', 0, {}, [], pairs).contact, [{ a: 'a', b: 'b', friction: 0.15 }, { a: 'b', b: 'c', friction: 0 }]);
  assert.equal('contact' in stressRequest('p', 'a', 0, {}), false);      // all glued, as before
  for (const wrong of ['', undefined, 'steel', '-1', '6', '1e9']) assert.equal(frictionOf(wrong), null, String(wrong));
  const row = { state: 'presses', area_mm2: 50, whole_mm2: 200, friction: 0.3, gap_mm: 0.002, slip_mm: 0 };
  assert.equal(pairText(row), 'presses on 25 % of it, does not slide, gap up to 0.002 mm');
  assert.equal(pairText({ ...row, state: 'slides', area_mm2: 200, gap_mm: 0, slip_mm: 0.5 }), 'presses on all of it, slides 0.5 mm');
  assert.equal(pairText({ ...row, state: 'open', gap_mm: 0.6 }), 'open, carries nothing, gap 0.6 mm');
});
