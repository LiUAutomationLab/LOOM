// Audit round 3, assembly (2026-12-09): the rows of the design-tools audit that were "Done (partly)". The server side is in tests/test_audit_r3_*.py.
// Run: node --test test-audit-r3-asm.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { across, assemblyMotions, bodyMotions, dofGlyph, mateAxis, mateMotions } from './src/dofTriad.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-9);

// Audit AS-013 (2026-12-09): the DOF each mate leaves was told in the Browser only; now a small triad in 3D on the selected part.
test('AS-013: the motions a mate leaves, as arrows and rings', () => {
  assert.deepEqual(mateAxis({ toNx: '1', toNy: '0', toNz: '0' }), [1, 0, 0]);
  assert.deepEqual(mateAxis({ toPoint: 'Pick(10 mm, 0 mm, 5 mm, 0, -1, 0)' }), [0, -1, 0], 'a face pick says the normal');
  assert.deepEqual(mateAxis({}), [0, 0, 1]);
  const hinge = mateMotions({ class: 'Geometry.Joints.RevoluteJoint', bindings: { toNx: '0', toNy: '1', toNz: '0' } });
  assert.deepEqual(hinge, { slides: [], turns: [[0, 1, 0]] });
  assert.deepEqual(mateMotions({ class: 'Geometry.Joints.RigidJoint', bindings: {} }), { slides: [], turns: [] });
  const face = mateMotions({ class: 'Geometry.Joints.Constrain', bindings: { kind: '"coincident"', toPoint: 'Pick(0, 0, 0, 0, 0, 1)' } });
  assert.equal(face.slides.length, 2);
  assert.ok(face.slides.every(v => Math.abs(v[2]) < 1e-9), 'slides over the face');
  assert.equal(mateMotions({ class: 'Geometry.Joints.Constrain', bindings: { kind: '"concentric"' } }).slides.length, 1);
  assert.equal(mateMotions({ class: 'Geometry.Joints.BallJoint', bindings: {} }).turns.length, 3);
  assert.equal(mateMotions({ class: 'Geometry.Joints.MateSet', bindings: {} }), null, 'MateSet works its own out');
  const [u, v] = across([0, 0, 1]);
  assert.ok(Math.abs(u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) < 1e-9 && Math.abs(u[2]) < 1e-9);
});

test('AS-013: a body is read by the mate in its call chain, else by its part\'s state', () => {
  const motions = { mates: [{ name: 'hinge', class: 'Geometry.Joints.SliderJoint', bindings: { toNx: '1', toNy: '0', toNz: '0' } }], parts: { lid: 'mated', base: 'fixed', cup: 'free' } };
  const slid = bodyMotions(['lid', 'hinge'], motions);
  assert.equal(slid.by, 'hinge');
  assert.ok(near(slid.slides[0], [1, 0, 0]));
  assert.deepEqual(bodyMotions(['base'], motions), { slides: [], turns: [], by: 'base' });
  assert.equal(bodyMotions(['cup'], motions).turns.length, 3);
  assert.equal(bodyMotions(['plate'], motions), null, 'not a part: nothing drawn');
  const record = { mates: [{ module: { name: 'hinge', class: 'Geometry.Joints.RevoluteJoint', bindings: { angle: '0 deg' } } }], components: [{ module: { name: 'lid' }, state: 'mated' }] };
  assert.deepEqual(assemblyMotions(record, 'A.mt'), { path: 'A.mt', mates: [{ name: 'hinge', class: 'Geometry.Joints.RevoluteJoint', bindings: { angle: '0 deg' } }], parts: { lid: 'mated' } });
});

test('AS-013: the glyph has two arrows per slide, a ring per turn, a dot when locked; the view and Browser are wired', () => {
  const glyph = dofGlyph({ slides: [[1, 0, 0]], turns: [[0, 0, 1]] }, 1);
  assert.equal(glyph.children.filter(child => child instanceof THREE.ArrowHelper).length, 2);
  const ring = glyph.children.find(child => child.geometry?.type === 'TorusGeometry');
  const axis = new THREE.Vector3(0, 0, 1).applyQuaternion(ring.quaternion);
  assert.ok(Math.abs(axis.y - 1) < 1e-9, 'model Z is the scene\'s y');
  assert.equal(dofGlyph({ slides: [], turns: [] }, 1).children[0].geometry.type, 'SphereGeometry');
  assert.match(source('ThreeWireframe.jsx'), /attachDofTriad\(\{scene,meshes:\(\)=>nativeMeshes,chainOf:id=>current\.current\.selectionInfo\?\.\[id\]\?\.callChain/);
  assert.match(source('ThreeWireframe.jsx'), /dofTriad\.dispose\(\)/);
  assert.match(source('BrowserTree.jsx'), /new CustomEvent\('mt-assembly-motions', \{ detail: JSON\.parse\(motionsText\) \}\)/);
});

// Audit AS-010 round 3 (2026-12-09): a mate's pick can be saved as a frame from its row (tests/test_audit_r3_as010_pick_names.py: the server).
test('AS-010: Save pick as a frame on a mate row with a picked point', async () => {
  const { mateFrameItems } = await import('./src/mateFrameItems.js');
  const items = mateFrameItems({ name: 'fit', bindings: { solid: 'cup.solid', parent: 'box.solid', fromPoint: 'Pick(1 mm, 0 mm, 0 mm, 0, 0, -1, "cup")', toPoint: 'Pick(10 mm, 0 mm, 5 mm, 0, 0, 1, "box.pad")' } });
  assert.deepEqual(items.map(item => item.id), ['frame-to', 'frame-from', undefined]);
  assert.deepEqual(items[0].run, { type: 'command', command: 'joint.pick_frame', params: { name: 'fit', side: 'to' } });
  assert.match(items[0].label, /on box$/);
  assert.deepEqual(mateFrameItems({ name: 'fit', bindings: { parent: 'box.solid', toPoint: 'boxTop.point' } }), [], 'a point read from a module is a frame already');
  assert.deepEqual(mateFrameItems({ name: 'fit', bindings: { parent: 'box.solid', toPoint: 'Pick(0, 0, 0)', toFrame: '"parent"' } }), []);
  assert.match(source('BrowserTree.jsx'), /\.\.\.mateFrameItems\(menu\.module\),/);
});

// Audit AS-001 round 3 (2026-12-09): one Mate with Standard / Advanced / Mechanical tabs over its kinds.
test('AS-001: the Mate kinds are grouped in three tabs; a kind may be Constrain with its kind written', async () => {
  const { kindTabs, currentKind, kindsIn } = await import('./src/mateKindTabs.js');
  const map = source('commandMap.js');
  const mates = [...map.matchAll(/\{ label: '([^']+)', icon: '[^']+', group: 'Mate', tab: '(\w+)'/g)].map(match => [match[1], match[2]]);
  assert.deepEqual(Object.fromEntries(mates), { Mate: 'Standard', 'Mate many': 'Standard', Rigid: 'Standard', Revolute: 'Mechanical', Slider: 'Mechanical',
    Cylindrical: 'Mechanical', Ball: 'Mechanical', Planar: 'Advanced', 'Pin-slot': 'Mechanical', 'Face mate': 'Standard', Constrain: 'Standard', 'Mate set': 'Advanced',
    Symmetric: 'Advanced', Width: 'Advanced', 'Profile centre': 'Advanced', 'Limit distance': 'Advanced', 'Limit angle': 'Advanced', Path: 'Advanced', Universal: 'Mechanical' });
  const C = 'Geometry.Joints.Constrain';
  const kinds = [{ class: 'Geometry.Assembly.MateSolid', label: 'Mate', tab: 'Standard' }, { class: C, label: 'Constrain', tab: 'Standard', bindings: null },
    { class: C, label: 'Symmetric', tab: 'Advanced', bindings: { kind: '"symmetric"' } }, { class: 'Geometry.Joints.RevoluteJoint', label: 'Revolute', tab: 'Mechanical' }];
  assert.deepEqual(kindTabs(kinds), ['Standard', 'Advanced', 'Mechanical']);
  assert.equal(currentKind(kinds, C, { kind: '"symmetric"' }).label, 'Symmetric');
  assert.equal(currentKind(kinds, C, { kind: '"distance"' }).label, 'Constrain', 'another Constrain kind is plain Constrain');
  assert.equal(currentKind(kinds, C, {}).label, 'Constrain');
  assert.deepEqual(kindsIn(kinds, 'Mechanical').map(kind => kind.label), ['Revolute']);
  assert.match(source('ModuleForm.jsx'), /kinds\.some\(kind => kind\.tab\) \? <MateKindTabs kinds=\{kinds\} cls=\{module\.class\} values=\{values\} onKind=\{onKind\} \/> : <select/);
  assert.match(source('Ribbon.jsx'), /\.\.\.\(command\.tab \? \{ tab: command\.tab, bindings: command\.bindings \|\| null \} : \{\}\)/);
  assert.match(source('Ribbon.jsx'), /if \(cls === inserting\?\.class\) \{ if \(!bindings\) delete carried\.current\.kind; insertRun\.current \+= 1;/);
});

// Audit AS-009 round 3 (2026-12-09): the new mates say what motion they leave (tests/test_audit_r3_as009_mates.py: the kernel).
test('AS-009: universal joint, path mate and the advanced Constrain kinds in the DOF words and triad', async () => {
  const { mateFreedom } = await import('./src/mateFreedom.js');
  assert.equal(mateFreedom({ class: 'Geometry.Joints.UniversalJoint', bindings: {} }).text, '2 DOF left: turns about two crossed axes');
  assert.equal(mateFreedom({ class: 'Geometry.Joints.PathMate', bindings: {} }).dof, 1);
  assert.equal(mateFreedom({ class: 'Geometry.Joints.Constrain', bindings: { kind: '"profileCentre"' } }).dof, 1);
  assert.equal(mateMotions({ class: 'Geometry.Joints.UniversalJoint', bindings: {} }).turns.length, 2);
  assert.equal(mateMotions({ class: 'Geometry.Joints.Constrain', bindings: { kind: '"width"' } }).slides.length, 2);
});

// Audit AS-015 round 3 (2026-12-09): the pattern question takes a turn for a circular pattern; Mirror component asks for the plane.
test('AS-015: circular pattern and Mirror component from the Browser', async () => {
  const { patternStep, mirrorPlane } = await import('./src/componentPattern.js');
  assert.deepEqual(patternStep('6, 60 deg'), { count: 6, kind: 'circular', angle: 60, cx: 0, cy: 0 });
  assert.deepEqual(patternStep('4 round'), { count: 4, kind: 'circular', angle: 0, cx: 0, cy: 0 });
  assert.deepEqual(patternStep('4, 90°, 50, 30'), { count: 4, kind: 'circular', angle: 90, cx: 50, cy: 30 });
  assert.deepEqual(patternStep('3, 50, 0, 0'), { count: 3, dx: 50, dy: 0, dz: 0 }, 'a row as before');
  assert.equal(patternStep('1, 60 deg'), null);
  assert.deepEqual(mirrorPlane('xz, 10'), { plane: 'XZ', offset: 10 });
  assert.equal(mirrorPlane('AB'), null);
  assert.match(source('commandMap.js'), /label: 'Mirror component', icon: 'FlipHorizontal2', action: 'module:mirrorComponent'/);
  assert.match(source('BrowserTree.jsx'), /moduleTools\.run\('component\.mirror', \{ name: module\.name, \.\.\.plane \}\)/);
});

// Audit AS-012 round 3 (2026-12-09): Alt-drag a part onto another opens the Mate panel with the likely mate, the dragged part moving.
test('AS-012: Alt-drag from a face of one part onto a face of another mates them', async () => {
  const { altDragMateInsert, attachAltDragMate, DRAG_PIXELS } = await import('./src/altDragMate.js');
  const face = (normal, solid, at) => ({ kind: 'face', facts: { planar: true, normal }, at, way: normal, solid });
  const made = altDragMateInsert(face([0, 0, -1], 'block.solid', [0, 0, 0]), face([0, 0, 1], 'table.solid', [0.1, 0, 0.01]));
  assert.equal(made.class, 'Geometry.Joints.Constrain');
  assert.equal(made.bindings.solid, 'block.solid');
  assert.equal(made.bindings.parent, 'table.solid');
  assert.equal(made.kind, 'coincident');
  assert.equal(altDragMateInsert(face([0, 0, 1], 'a.solid', [0, 0, 0]), face([0, 0, 1], 'a.solid', [0, 0, 0.01])), null, 'one part onto itself');
  // the drag itself: an Alt press on the block, let go on the table, inserts; an Alt-click that does not move does not
  const listeners = {}, dom = { style: {}, addEventListener: (name, fn) => { listeners[name] = fn; }, removeEventListener: () => {} };
  const ups = []; const realWindow = globalThis.window;
  globalThis.window = { addEventListener: (name, fn) => ups.push(fn), removeEventListener: () => {}, dispatchEvent: () => {} };
  try {
    const inserted = [], controls = { enabled: true };
    const picks = { 10: face([0, 0, -1], 'block.solid', [0, 0, 0]), 90: face([0, 0, 1], 'table.solid', [0.1, 0, 0.01]) };
    attachAltDragMate({ dom, controls, pick: event => picks[event.clientX] || null, onInsert: detail => inserted.push(detail) });
    listeners.pointerdown({ button: 0, altKey: true, clientX: 10, clientY: 10 });
    assert.equal(controls.enabled, false, 'no orbit while dragging');
    ups[0]({ clientX: 90, clientY: 10 });
    assert.equal(controls.enabled, true);
    assert.equal(inserted.length, 1);
    assert.equal(inserted[0].bindings.parent, 'table.solid');
    listeners.pointerdown({ button: 0, altKey: true, clientX: 10, clientY: 10 });
    ups[0]({ clientX: 10 + DRAG_PIXELS - 2, clientY: 10 });
    assert.equal(inserted.length, 1, 'an Alt-click stays Select Other');
  } finally { globalThis.window = realWindow; }
  assert.match(source('ThreeWireframe.jsx'), /attachAltDragMate\(\{dom:renderer\.domElement,controls,pick:/);
});

// Audit AS-022 round 3 (2026-12-09): Auto explode on the ribbon; the Move triad edits an exploded step (tests/test_audit_r3_as022_explode.py: the server).
test('AS-022: Auto explode runs explode.auto; the triad writes an exploded step when let go', async () => {
  const { triadStatus } = await import('./src/partTriad.js');
  assert.match(source('commandMap.js'), /label: 'Auto explode', icon: 'Maximize', action: 'run:explode\.auto:\{"distance":50\}'/);
  assert.equal(triadStatus({ kind: 'explode', module: 'lid_explode', stopped: false }, 'translate'), 'Moves as exploded step lid_explode: a slide and a turn (R) both go in the step when you let go');   // the turn: AS-022, 2026-12-09
  assert.match(source('partTriad.js'), /export const dropWritesPlace = reply => reply\?\.kind === 'mates' \|\| reply\?\.kind === 'explode'/);   // and a free part placed by its bindings (AS-014)
  assert.match(source('partTriad.js'), /if \(dropWritesPlace\(reply\)\) \{ ask\('motion\.drag_write'/);
});

// Audit AS-014 round 3 (2026-12-09): one component node: the part and its PlaceSolid are one Browser row that says where the part is.
test('AS-014: a placed part is one component row with its transform; its placement leaves Features', async () => {
  const { assemblyTree, fromRecord, transformText } = await import('./src/assemblyTree.js');
  const { componentRowItems } = await import('./src/sceneContext.js');
  assert.equal(transformText({ dx: '100 mm', dy: '0 mm', dz: '5 mm', angle: '90 deg' }), 'at 100, 0, 5 mm, 90°');
  assert.equal(transformText({ dx: '0 mm', angle: '0 deg' }), '', 'not moved: nothing to say');
  const modules = [{ name: 'cup', class: 'Kitchen.Cup', bindings: {}, line: 3 },
    { name: 'cup_place_solid', class: 'Geometry.Operations.PlaceSolid', bindings: { solid: 'cup.solid', dx: '100 mm', angle: '90 deg' }, line: 4 }];
  const own = assemblyTree(modules, '');
  const cup = own.components.find(row => row.module.name === 'cup');
  assert.equal(cup.placement, 'cup_place_solid');
  assert.match(cup.note, /at 100, 0, 0 mm, 90°/);
  assert.ok(own.shown.has('cup_place_solid'), 'the placement is in the node, not under Features');
  const server = fromRecord({ components: [{ name: 'cup', class: 'Kitchen.Cup', state: 'placed', count: 1, holds: [] }], mates: [] }, modules);
  assert.ok(server.shown.has('cup_place_solid'));
  assert.ok(componentRowItems({ name: 'cup', bindings: {} }).some(item => item.id === 'place' && item.run.name === 'place'));
  assert.match(source('BrowserTree.jsx'), /moduleTools\.run\('component\.place', \{ name: module\.name, dx, dy, dz, angle \}\)/);
});

// Audit AS-027 round 3 (2026-12-09): several joints on one study timeline; a Motor run with parts colliding (tests/test_audit_r3_as027_motion.py).
test('AS-027: timeline tracks read from step: value keys; the Motor run asks for one motor and says the contacts', async () => {
  const { parseKeys, timelineTracks } = await import('./src/jointTimeline.js');
  const { scrubFrame } = await import('./src/motionViewport.js');
  assert.deepEqual(parseKeys('1: 0, 13: 90; 7=45', 13), [{ step: 1, value: 0 }, { step: 7, value: 45 }, { step: 13, value: 90 }]);
  assert.equal(parseKeys('1: 0, 14: 90', 13), null, 'a step past the end');
  assert.equal(parseKeys('1: 0, 1: 5', 13), null, 'a step twice');
  assert.deepEqual(timelineTracks([{ parameter: 'crank', text: '1: 0, 3: 20' }, { parameter: 'lift', text: '2: 40' }], 3).tracks,
    [{ parameter: 'crank', keys: [{ step: 1, value: 0 }, { step: 3, value: 20 }] }, { parameter: 'lift', keys: [{ step: 2, value: 40 }] }]);
  assert.match(timelineTracks([{ parameter: 'crank', text: '1: 0' }, { parameter: 'crank', text: '2: 5' }], 3).error, /two tracks/);
  assert.match(scrubFrame({ parameter: 'crank', frames: [{ ok: true, text: 'crank 10 deg, lift 40 mm', values: { crank: 10, lift: 40 }, contacts: [] }] }, 0).label, /^crank 10 deg, lift 40 mm/);
  const player = source('motion/MotionPlayer.jsx');
  assert.match(player, /\['motors', 'Motor'\]/);
  assert.match(player, /\.\.\.\(mode === 'motors' \? \{ motors: motorDrives\(joint, motorSpeed\) \} : \{\}\)/);
  assert.match(source('AssemblyTabs.jsx'), /<JointTimeline joints=\{joints\} rows=\{tracks\} setRows=\{setTracks\}/);
});
