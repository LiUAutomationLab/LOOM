// The marks on the Browser's components (design D, 2026-12-13) and the count in the ring.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { partMark, PART_STATE_TIPS } from './src/partState.js';
import { mateChains, partFreedom, partFreedoms } from './src/mateFreedom.js';
import { assemblyTree, currentAssembly } from './src/assemblyTree.js';
import { bodyMotions, mateAxis } from './src/dofTriad.js';

const joint = (name, kind, bindings = {}) => ({ name, class: `Geometry.Joints.${kind}`, bindings });

test('each state has a mark of its own: an anchor, a dot, a ring with the DOF', () => {
  assert.equal(partMark('fixed').icon, 'Anchor');
  assert.equal(partMark('mated', { dof: 0, text: '0 DOF: fixed to its parent' }).kind, 'dot');
  const ring = partMark('mated', { dof: 2, text: '2 DOF left: turns about and slides along Z (pin)' });
  assert.deepEqual([ring.kind, ring.text], ['ring', '2']);
  assert.match(ring.label, /^mated · .* · 2 DOF left: turns about and slides/);
  assert.equal(partMark('mated', { dof: null, most: 2, text: 'x' }).text, '≤2');
  assert.equal(partMark('mated').text, '≤6');        // never a dot ("cannot move") for what is not known
  const icons = Object.keys(PART_STATE_TIPS).map(state => partMark(state).icon).filter(Boolean);
  assert.equal(new Set(icons).size, 6);
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  for (const icon of icons) assert.match(tree, new RegExp(`STATE_ICONS = \\{[^}]*\\b${icon}\\b`));
});

test('two joints that each take the part stand side by side: the fork keeps its 1 DOF', () => {
  const at = { toPoint: 'headSeat.point', toNx: 'steerX', toNz: 'steerZ' };
  const free = partFreedom([joint('forkInHead', 'RevoluteJoint', { solid: 'fork.steerer', ...at }), joint('forkOnSteerer', 'RevoluteJoint', { solids: 'fork.parts', ...at })]);
  assert.equal(free.dof, 1);
  assert.match(free.text, /^1 DOF left: turns about its axis \(forkInHead, forkOnSteerer\)$/);
});

test('a joint on a joint adds its motion, unless it is the same motion again', () => {
  const spin = joint('onAxle', 'RevoluteJoint', { solids: 'wheel.parts', toNx: '0', toNy: '1', toNz: '0', toPoint: 'axle.point' });
  const steer = joint('steered', 'RevoluteJoint', { solids: 'onAxle.solids', toNx: 'steerX', toPoint: 'head.point' });
  assert.deepEqual(mateChains([spin, steer]).map(chain => chain.map(row => row.name)), [['onAxle', 'steered']]);
  assert.equal(partFreedom([spin, steer]).dof, 2);
  assert.equal(partFreedom([spin, { ...spin, name: 'again', bindings: { ...spin.bindings, solids: 'onAxle.solids' } }]).dof, 1);
  const painted = { name: 'paint', class: 'Geometry.Operations.AssignMaterial', bindings: { solid: 'onAxle.solids[0]' } };
  assert.equal(partFreedom([spin, { ...steer, bindings: { ...steer.bindings, solids: 'paint.solid' } }], [painted]).dof, 2);
  assert.equal(partFreedom([joint('a', 'RigidJoint', { solid: 'x.solid' }), joint('b', 'SliderJoint', { solid: 'a.solid' })]).dof, 1);
});

test('two face mates on one part, or a mate set, are not counted instead of counted wrong', () => {
  const face = joint('onFace', 'Constrain', { solid: 'lid.solid', kind: '"coincident"' }), axis = joint('onAxis', 'Constrain', { solid: 'onFace.solid', kind: '"concentric"' });
  assert.equal(partFreedom([face]).dof, 3);
  assert.equal(partFreedom([face, axis]).dof, null);
  assert.equal(partFreedom([joint('set', 'MateSet', { parts: '[lid.solid]' })]).dof, null);
});

test('a mate that moves several parts gives each its freedom', () => {
  const found = partFreedoms([{ module: joint('chainOnFrame', 'RigidJoint'), label: 'slice → frame', parts: ['slice', 'band'] }]);
  assert.deepEqual([found.get('slice').dof, found.get('band').dof], [0, 0]);
});

const part = (name, line, bindings = {}) => ({ name, class: 'Demo.library.Part', line, bindings });
test('until the server answers, only what is certain is said of a part', () => {
  const modules = [part('base', 1), part('lid', 2), part('tool', 3), { ...joint('hinge', 'RevoluteJoint', { solid: 'lid.solid', parent: 'base.solid' }), line: 4 }];
  const states = tree => Object.fromEntries(tree.components.map(row => [row.module.name, row.state]));
  assert.deepEqual(states(currentAssembly(null, modules, 'text')), { base: 'checking', lid: 'mated', tool: 'checking' });
  assert.deepEqual(states(currentAssembly({ failed: true }, modules, 'text')), { base: 'fixed', lid: 'mated', tool: 'free' });
  assert.equal(partMark('checking').kind, 'wait');
});

test('a joint with no parent only puts the base in the world: it is not mated', () => {
  const modules = [part('frame', 1), part('lid', 2), { ...joint('ground', 'RigidJoint', { solid: 'frame.body' }), line: 3 }, { ...joint('hinge', 'RevoluteJoint', { solids: 'lid.parts', parent: 'ground.solid' }), line: 4 }];
  assert.equal(assemblyTree(modules).components.find(row => row.module.name === 'frame').state, 'fixed');
  assert.equal(assemblyTree(modules.slice(0, 3)).components.find(row => row.module.name === 'frame').state, 'placed');
});

test('the triad in 3D adds joints up as the list does, and draws no way it does not know', () => {
  assert.equal(mateAxis({ toNx: 'steerX', toNy: '0', toNz: 'steerZ' }), null);
  assert.deepEqual(mateAxis({}), [0, 0, 1]);
  const spin = joint('spin', 'RevoluteJoint', { toNx: '0', toNy: '1', toNz: '0' }), slide = joint('slide', 'SliderJoint', { toNx: '1', toNy: '0', toNz: '0' });
  const both = bodyMotions(['wheel', 'spin', 'slide'], { mates: [spin, slide], parts: { wheel: 'mated' } });
  assert.deepEqual([both.turns.length, both.slides.length], [1, 1]);
  assert.equal(bodyMotions(['fork', 'steer'], { mates: [joint('steer', 'RevoluteJoint', { toNx: 'steerX' })], parts: { fork: 'mated' } }), null);
});

test('an axis written as a formula is read from the build, and a later joint turns it with the part (AS-087)', () => {
  const place = m => ({ placement: { m } }), still = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], quarter = [0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0];
  const trace = [{ instance_path: 'make_output.axle', outputs: { solids: [{ ...place(still), build: { to_axis: [0, 1, 0] } }] } },
    { instance_path: 'make_output.steer', outputs: { solid: { ...place(quarter), build: { to_axis: [0, 0, 1] } } } }];
  const mates = [joint('axle', 'RevoluteJoint', { toNx: 'a', toNy: 'b' }), joint('steer', 'RevoluteJoint', { toNx: 'steerX' })];
  assert.deepEqual(bodyMotions(['wheel', 'axle', 'steer'], { mates, parts: {} }, trace).turns, [[-1, 0, 0], [0, 0, 1]]);
  assert.equal(bodyMotions(['wheel', 'lid'], { mates: [joint('lid', 'AsBuiltJoint', { kind: '"revolute"' })], parts: {} }), null, 'no build, no arrow: not a guess');
});

test('the general joint counts and draws its ticked ways (AS-063)', async () => {
  const { mateFreedom } = await import('./src/mateFreedom.js');
  const ball = joint('ball', 'GeneralJoint', { freeZ: 'true', turnX: 'true', turnY: 'true' });
  assert.equal(mateFreedom(ball).text, '4 DOF left: slides along Z and turns about X, Y, Z of the joint');
  const drawn = bodyMotions(['ball'], { mates: [ball], parts: {} });
  assert.deepEqual([drawn.slides, drawn.turns.length], [[[0, 0, 1]], 3]);
});

test('several face mates on one part are counted together, from the build (AS-087)', async () => {
  const { freedomLeft } = await import('./src/mateRank.js');
  const { partFreedom } = await import('./src/mateFreedom.js');
  const face = (at, axis) => ({ at, axis, free: 'plane' }), box = { bounds: [0, 0, 0, .04, .02, .01] };
  assert.deepEqual([freedomLeft([face([0, 0, 0], [0, 0, 1])], box).dof, freedomLeft([face([0, 0, 0], [0, 0, 1])], box).text], [3, 'slides along X and Y; turns about Z']);
  const two = freedomLeft([face([0, 0, 0], [0, 0, 1]), face([0, .01, 0], [0, 1, 0])], box);
  assert.deepEqual([two.dof, two.slides, two.turns], [1, [[1, 0, 0]], []]);
  assert.equal(freedomLeft([face([0, 0, 0], [0, 0, 1]), face([0, 0, 0], [0, 1, 0]), face([0, 0, 0], [1, 0, 0])], box).dof, 0);
  const hole = { at: [.01, .01, 0], axis: [0, 0, 1], free: 'line' };
  assert.deepEqual([freedomLeft([face([0, 0, 0], [0, 0, 1]), hole], box).dof, freedomLeft([hole, { ...hole, at: [.03, .01, 0] }, face([0, 0, 0], [0, 0, 1])], box).dof], [1, 0]);      // on one pin it turns; on two it does not
  const mates = [joint('a', 'Constrain', { solid: 'block.solid' }), joint('b', 'Constrain', { solid: 'a.solid' })];
  const trace = [{ instance_path: 'make_output.b', outputs: { solid: { ...box, mated: [face([0, 0, 0], [0, 0, 1]), hole] } } }];
  assert.equal(partFreedom(mates, [], trace).text, '1 DOF left: turns about Z (a, b)');
  assert.equal(partFreedom(mates, [], null).dof, null, 'not built yet: not known, not guessed');
  const set = [joint('links', 'MateSet', {})], freed = (ways, parts) => [{ instance_path: 'make_output.links', outputs: { freedom: ways, solids: Array(parts).fill({}) } }];
  assert.deepEqual([partFreedom(set, [], freed(2, 1)).dof, partFreedom(set, [], freed(1, 3)).dof, partFreedom(set, [], freed(0, 3)).dof], [2, null, 0]);
});
