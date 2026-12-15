// Instant3D (audit PF-014, PF-015, Proposal J, 2026-12-08): a dragged face edits the size of the feature that made it; a double-clicked face shows
// that feature's sizes and its sketch's dimensions as pills that edit in place. Pure helpers, plus source checks of the wiring in the 3D view.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { dragEditable, drivingFields, featureDragEdit, featurePillRows, ownStep, pillEditBindings, sketchPillRows } from './src/instant3d.js';
import { rulerPath } from './src/faceDrag.js';
import { builtPlanes, resolvePlane } from './src/sketchProfiles.js';

const XY = { origin: [0, 0, 0], normal: [0, 0, 1] };
const extrude = bindings => ({ name: 'boss', class: 'Geometry.Solids.Extrude', bindings: { profile: 'sk.profile', plane: 'sk.plane', ...bindings } });
const drag = (point, direction, metres) => ({ point, direction, metres });
const mm = { units: 'mm' };

// Hands-on PF-015 (2026-12-08)
test('dragging the far face of a blind extrude edits its distance, not a Press pull', () => {
  const out = featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0.01, 0.01, 0.02], [0, 0, 1], 0.005), mm);
  assert.deepEqual(out.bindings, { distance: '25 mm' });
  assert.equal(out.field, 'distance');
  assert.equal(featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0.01, 0.01, 0.02], [0, 0, 1], -0.004), mm).bindings.distance, '16 mm');
});

test('a cut: pulling the pocket floor up makes the cut shallower', () => {
  const cut = extrude({ operation: '"cut"', flip: 'true', distance: '10 mm' });
  const out = featureDragEdit(cut, { origin: [0, 0, 0.03], normal: [0, 0, 1] }, drag([0.01, 0.01, 0.02], [0, 0, 1], 0.002), mm);
  assert.deepEqual(out.bindings, { distance: '8 mm' });
});

test('mid plane grows by twice the pull, from either face', () => {
  const mid = extrude({ end: '"mid plane"', distance: '20 mm' });
  assert.equal(featureDragEdit(mid, XY, drag([0, 0, 0.01], [0, 0, 1], 0.001), mm).bindings.distance, '22 mm');
  assert.equal(featureDragEdit(mid, XY, drag([0, 0, -0.01], [0, 0, -1], 0.001), mm).bindings.distance, '22 mm');
});

test('the far face of Direction 2 edits distance2; an up-to end edits its offset', () => {
  const two = extrude({ distance: '20 mm', end2: '"blind"', distance2: '5 mm' });
  assert.deepEqual(featureDragEdit(two, XY, drag([0, 0, -0.005], [0, 0, -1], 0.002), mm).bindings, { distance2: '7 mm' });
  const toPlane = extrude({ end: '"up to plane"', toPlane: '[top.plane]' });
  assert.deepEqual(featureDragEdit(toPlane, XY, drag([0, 0, 0.05], [0, 0, 1], 0.002), mm).bindings, { offset: '2 mm' });
});

test('the start face moves the start (from offset) and keeps the far end where it is', () => {
  const out = featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0, 0, 0], [0, 0, -1], 0.003), mm);
  assert.deepEqual(out.bindings, { fromOffset: '-3 mm', from: '"offset"', distance: '23 mm' });
});

test('a written default, a signed older class and a value set by a parameter', () => {
  const plain = featureDragEdit(extrude({}), XY, drag([0, 0, 0.01], [0, 0, 1], 0.005), { units: 'mm', defaults: { distance: '10 mm' } });
  assert.equal(plain.bindings.distance, '15 mm');
  const older = { name: 'e', class: 'Geometry.Solids.ExtrudeClosedProfile', bindings: { distance: '-10 mm', plane: 'Origin.XY' } };
  assert.equal(featureDragEdit(older, XY, drag([0, 0, -0.01], [0, 0, -1], 0.002), mm).bindings.distance, '-12 mm');
  const driven = featureDragEdit(extrude({ distance: 'inputs.depth' }), XY, drag([0, 0, 0.02], [0, 0, 1], 0.005), mm);
  assert.match(driven.refused, /inputs\.depth/);
  assert.equal(driven.bindings, undefined);
});

test('no edit: a side wall, a face at another height, a drag through zero, another class', () => {
  assert.equal(featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0.02, 0, 0.01], [1, 0, 0], 0.005), mm), null);
  assert.equal(featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0, 0, 0.015], [0, 0, 1], 0.005), mm), null);
  assert.match(featureDragEdit(extrude({ distance: '20 mm' }), XY, drag([0, 0, 0.02], [0, 0, 1], -0.03), mm).refused, /zero/);
  assert.equal(featureDragEdit({ name: 'f', class: 'Geometry.Operations.FilletEdges', bindings: {} }, XY, drag([0, 0, 0.02], [0, 0, 1], 0.005), mm), null);
  assert.equal(dragEditable('Geometry.Solids.Extrude'), true);
  assert.equal(dragEditable('Geometry.Operations.PressPullFaces'), false);
  assert.equal(ownStep({ module: 'boss', path: 'make_output.boss' }), true);
  assert.equal(ownStep({ module: 'leg', path: 'make_output.leg.extrude1' }), false);     // made inside a module of the user's own
});

test('the ruler ticks along the arrow at a step the zoom allows', () => {
  const path = rulerPath([0, 0], [1000, 0], 0.05);          // 1 px per mm: a tick every 10 mm
  assert.equal((path.match(/M/g) || []).length, 6);
  assert.equal(rulerPath([0, 0], [1000, 0], 0), '');
  assert.equal((rulerPath([0, 0], [20000, 0], -0.002).match(/M/g) || []).length, 5);     // 20 px per mm: every 0.5 mm, the other way
});

// Hands-on PF-014 (2026-12-08)
const PARAMETERS = [{ name: 'operation', type: 'String', default: '"new"' }, { name: 'distance', type: 'Length', default: '10 mm' }, { name: 'draft', type: 'Angle', default: '0 deg' },
  { name: 'distance2', type: 'Length', default: '10 mm' }, { name: 'wall', type: 'Length', default: '2 mm' }];
const SKETCH = { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'Origin.XY', entities: '["line l1 0 0 40mm 0", "circle c1 0 0 5mm", "dim distance p1 p2 #0", "dim radius c1 #1"]', dimensions: '[40 mm, inputs.r]' } };

test('the pills: the feature\'s written numbers and driving size, then its sketch\'s dimensions', () => {
  const boss = extrude({ distance: '20 mm', draft: '3 deg' });
  const rows = featurePillRows(boss, PARAMETERS, [SKETCH, boss]);
  assert.deepEqual(rows.map(row => [row.kind, row.label, row.text, row.editable]), [
    ['feature', 'distance', '20 mm', true], ['feature', 'draft', '3 deg', true],
    ['sketch', 'distance p1–p2', '40 mm', true], ['sketch', 'radius c1', 'inputs.r', false]]);
  // a driving size left to the class default still shows; the defaults nobody chose (wall, distance2) do not
  assert.deepEqual(featurePillRows(extrude({}), PARAMETERS, []).map(row => [row.field, row.text]), [['distance', '10 mm']]);
  assert.deepEqual(drivingFields(extrude({ end2: '"blind"' })), ['distance', 'distance2']);
  assert.deepEqual(sketchPillRows(SKETCH).map(row => row.index), [0, 1]);
  // live check 2026-12-08: written but switched off (Direction 2 none, Thin false) is no pill, as the panel hides those rows
  const off = extrude({ distance: '10 mm', end2: '"none"', distance2: '10 mm', thin: 'false', wall: '2 mm' });
  assert.deepEqual(featurePillRows(off, PARAMETERS, []).map(row => row.field), ['distance']);
  const on = extrude({ distance: '10 mm', end2: '"blind"', distance2: '5 mm', thin: 'true', wall: '2 mm' });
  assert.deepEqual(featurePillRows(on, PARAMETERS, []).map(row => row.field), ['distance', 'distance2', 'wall']);
});

test('a pill writes its one input, or its one entry of the sketch\'s list', () => {
  const boss = extrude({ distance: '20 mm' }), rows = featurePillRows(boss, PARAMETERS, [SKETCH, boss]);
  assert.deepEqual(pillEditBindings(rows[0], '25', [SKETCH, boss], 'mm'), { name: 'boss', bindings: { distance: '25 mm' } });
  assert.deepEqual(pillEditBindings(rows[1], '50 mm', [SKETCH, boss], 'mm'), { name: 'sk', bindings: { dimensions: '[50 mm, inputs.r]' } });
  assert.equal(pillEditBindings(rows[2], '6', [SKETCH, boss], 'mm'), null);      // set by a parameter: not edited here
  assert.equal(pillEditBindings(rows[0], '  ', [SKETCH, boss], 'mm'), null);
});

test('wiring: double-click shows the pills, a picked flat face has an arrow and takes a typed distance, the workspace edits the maker', () => {
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /mt-feature-dimensions/);
  assert.match(view, /attachFeaturePills\(/);
  assert.match(view, /featurePills\.draw\(\)/);
  assert.match(view, /featurePills\.dispose\(\)/);
  assert.match(view, /const showFaceArrow = /);
  assert.match(view, /if \(!handle && !showFaceArrow\(\)\) return;/);
  assert.match(view, /applyHandleText\(text, true\)/);
  assert.match(view, /rulerPath\(/);
  const workspace = readFileSync(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(workspace, /useInstant3D\(\{/);
  assert.doesNotMatch(workspace, /faceDragCommand/);      // one place handles a face drag: useInstant3D.js
  const hook = readFileSync(new URL('./src/useInstant3D.js', import.meta.url), 'utf8');
  assert.match(hook, /featureDragEdit\(/);
  assert.match(hook, /faceDragCommand\(/);                // the fallback for a face with no editable maker
  const pills = readFileSync(new URL('./src/FeaturePills.jsx', import.meta.url), 'utf8');
  assert.match(pills, /<ValueBox /);
  assert.match(pills, /event\.key === 'Escape'/);
});

test('a face of a sketch with an origin and a horizontal of its own is dragged as any other (SK-004)', () => {
  const at = (x, y, z) => ({ coordinates: [x, y, z] }), trace = inputs => [{ instance_path: 'M.b', operation: 'createSketch', inputs: { plane: { origin: [0, 0, 0.012], normal: [0, 0, 1] }, ...inputs } }];
  const boss = { name: 'boss', class: 'Geometry.Solids.ExtrudeClosedProfile', bindings: { plane: 'b.plane', distance: '8 mm' } }, drag = { point: [0.02, 0.01, 0.02], direction: [0, 0, 1], metres: 0.0075 };
  const pulled = inputs => featureDragEdit(boss, resolvePlane('b.plane', [{ name: 'b', bindings: { plane: 'up.plane' } }], builtPlanes({ program_trace: trace(inputs) })), drag, { units: 'mm', decimals: 2 })?.bindings;
  assert.deepEqual(pulled({}), { distance: '15.5 mm' });
  assert.deepEqual(pulled({ origin: [at(0.02, 0.01, 0)], horizontal: [{ startPoint: at(0.02, 0.01, 0), endPoint: at(-0.03, 0.02, 0) }] }), { distance: '15.5 mm' });
});
test('an arrow drawn longer than its value is moved from where it is (a 7 mm pull of a face gave 21 mm)', () => {
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /handleDrag\.lead = handle\.tip[^;]+- handle\.value;/);
  assert.match(view, /if \(distance !== null\) distance -= handleDrag\.lead \|\| 0;\s+if \(handle\.face &&/);
});
