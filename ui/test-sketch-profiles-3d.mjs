// Sketches drawn in the 3D view (ui/src/sketchProfiles.js, CM052) and the Browser's sketch menu rows. Run: node test-sketch-profiles-3d.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { chainLoops, dimensionMarks, displayOf, frameOf, nestLoops, resolvePlane, sketch3dDrawing, sketchDrawing, toModel } from './src/sketchProfiles.js';
import { sketchRowItems } from './src/sceneContext.js';

const square = (s, o = 0) => [[[o, o], [o + s, o]], [[o + s, o], [o + s, o + s]], [[o + s, o + s], [o, o + s]], [[o, o + s], [o, o]]];

test('a sketch plane: the origin planes, a built plane, or the plane of the module read', () => {
  assert.deepEqual(resolvePlane('Origin.XZ').normal, [0, -1, 0]);
  const modules = [{ name: 'top', class: 'Geometry.Planes.StandardPlane', bindings: { orientation: '"XY"' } }, { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'top.plane' } }];
  assert.deepEqual(resolvePlane('top.plane', modules).normal, [0, 0, 1]);
  assert.deepEqual(resolvePlane('off.plane', modules, [{ module: 'off', origin: [0, 0, 0.05], normal: [0, 0, 1] }]).origin, [0, 0, 0.05]);
  assert.deepEqual(resolvePlane('sk.plane', modules).normal, [0, 0, 1]);
  assert.equal(resolvePlane('nothing.plane', modules), null);
  const front = frameOf({ origin: [0, 0, 0], normal: [0, -1, 0] });   // the front plane: u is X, v is Z, as the sketch editor draws it
  assert.deepEqual(toModel(front, [0.1, 0.2]).map(value => Number(value.toFixed(12)) + 0), [0.1, 0, 0.2]);
});

test('closed profiles: edges chained into loops, holes found inside', () => {
  const loops = chainLoops([...square(1), ...square(0.2, 0.4)]);
  assert.equal(loops.length, 2);
  const regions = nestLoops(loops);
  assert.equal(regions.length, 1);
  assert.equal(regions[0].holes.length, 1);
  assert.equal(chainLoops(square(1).slice(0, 3)).length, 0);   // an open outline is no profile
  const circle = Array.from({ length: 9 }, (_, i) => [Math.cos(i * Math.PI / 4), Math.sin(i * Math.PI / 4)]);
  assert.equal(chainLoops([circle]).length, 1);
});

test('the drawing of a solved sketch: lines on the plane, construction apart, the profile only when it closes, dimension labels', () => {
  const module = { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { entities: '["point a 0.1 0", "line l1 O a", "dim distance O a #0"]', dimensions: '[width = 100 mm]' } };
  const solved = { samples: { l1: [[0, 0], [0.1, 0]], c1: [[0, 0], [0, 0.1]] }, construction: ['c1'], closed: false, points: { O: [0, 0], a: [0.1, 0] } };
  const drawing = sketchDrawing(module, { origin: [0, 0, 0], normal: [0, 0, 1] }, solved, []);
  assert.equal(drawing.lines.length, 1); assert.equal(drawing.construction.length, 1); assert.equal(drawing.regions.length, 0);
  assert.equal(drawing.dims.length, 1);
  assert.match(drawing.dims[0].text, /width = 100 mm/);
  assert.deepEqual(drawing.dims[0].at.map(value => Number(value.toFixed(9)) + 0), [0.05, 0, 0]);
  assert.equal(dimensionMarks(['point c 0 0', 'circle k c 0.02', 'dim diameter k 40mm'], [], {}, [])[0].text, '⌀40 mm');
  const path = sketch3dDrawing({ name: 'p3', bindings: { entities: '["point a 0 0 0", "point b 0.1 0 0.1", "line l1 a b"]' } });
  assert.deepEqual(path.lines, [[[0, 0, 0], [0.1, 0, 0.1]]]);
});

test('a sketch a feature uses is hidden by default; the menu offers Show, Hide Profile and Show Dimensions', () => {
  const modules = [{ name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: {} }, { name: 'ex', class: 'Geometry.Solids.ExtrudeClosedProfile', bindings: { profile: 'sk.profile' } }, { name: 'free', class: 'Geometry.Sketches.Sketch', bindings: {} }];
  assert.deepEqual(displayOf('sk', modules), { shown: false, profile: true, dims: false });
  assert.equal(displayOf('free', modules).shown, true);
  assert.equal(displayOf('sk', modules, { shown: true, dims: true }).dims, true);
  const ids = items => items.filter(item => !item.rule).map(item => `${item.id}:${item.label}`);
  const rows = ids(sketchRowItems(modules[2], [], displayOf('free', modules)));
  assert.deepEqual(rows.slice(0, 3), ['sketch-show:Hide', 'sketch-profile:Hide Profile', 'sketch-dims:Show Dimensions']);
  const hidden = sketchRowItems(modules[0], [], displayOf('sk', modules));
  assert.equal(hidden[0].label, 'Show');
  assert.equal(hidden.find(item => item.id === 'sketch-dims').disabled, true);
  assert.deepEqual(hidden[0].run, { type: 'sketch-display', module: 'sk', what: 'shown', value: true });
  assert.deepEqual(ids(sketchRowItems({ name: 'p3', class: 'Geometry.Sketches.Sketch3D' }, [], { shown: true, profile: true, dims: false })), ['sketch-show:Hide', 'zoom-sketch:Zoom to Selection', 'find-timeline:Find in Timeline']);
  assert.deepEqual(hidden.find(item => item.id === 'zoom-sketch').run, { type: 'view', detail: { action: 'view:zoomSelection', sketch: 'sk' } });   // F-f: Zoom to Selection on a sketch's tree row
  assert.equal(hidden.find(item => item.id === 'zoom-sketch').disabled, true, 'a hidden sketch has no curves to zoom to');
});

test('a sketch whose plane or centre line is read, not its drawing, stays shown (pass 5: an offset plane from its plane hid it)', async () => {
  const { sketchUsed } = await import('./src/sketchProfiles.js');
  const modules = [{ name: 'sketch1', bindings: {} }, { name: 'plane1', bindings: { plane: 'sketch1.plane', distance: '50 mm' } }, { name: 'sketch2', bindings: { plane: 'plane1.plane' } }];
  assert.equal(sketchUsed('sketch1', modules), false);
  assert.equal(sketchUsed('sketch1', [...modules, { name: 'rev', bindings: { profile: 'other.profile', axis: 'sketch1.axis' } }]), false);
  assert.equal(sketchUsed('sketch1', [...modules, { name: 'loft1', bindings: { profiles: '[sketch1.profile, sketch2.profile]' } }]), true);
});

import { builtPlanes } from './src/sketchProfiles.js';
test('a sketch on a plane that is not a model output still finds its plane, from the build trace (AftStringer, 2026-11-24)', () => {
  const wireframe = { planes: [{ module: 'front', origin: [0, 0, 0], normal: [0, -1, 0] }], program_trace: [
    { instance_path: 'make_output', outputs: {} },
    { instance_path: 'make_output.webPlane', outputs: { plane: { origin: [5, 0, 0], normal: [1, 0, 0], owner: 'make_output.webPlane' } } },
    { instance_path: 'make_output.front', outputs: { plane: { origin: [9, 9, 9], normal: [0, 0, 1] } } },        // an output already: wireframe.planes wins
    { instance_path: 'make_output.webPlane.inner', outputs: { plane: { origin: [7, 7, 7], normal: [0, 0, 1] } } },   // inside a module: not its own plane
  ] };
  const planes = builtPlanes(wireframe);
  assert.deepEqual(planes.map(row => row.module), ['front', 'webPlane']);
  const modules = [{ name: 'webPlane', class: 'Geometry.Planes.PlaneThroughPointNormal', bindings: {} }, { name: 'webSketch', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'webPlane.plane' } }];
  assert.deepEqual(resolvePlane('webPlane.plane', modules, planes), { origin: [5, 0, 0], normal: [1, 0, 0] });
  assert.equal(resolvePlane('webPlane.plane', modules, wireframe.planes), null, 'outputs alone did not know it');
  assert.deepEqual(builtPlanes(null), []);
});

import { describePlane } from './src/sketchProfiles.js';
test('a sketch plane is said in words: which plane, and how it sits', () => {
  const modules = [
    { name: 'webAt', class: 'Geometry.Points.PointXYZ', bindings: {} },
    { name: 'webPlane', class: 'Geometry.Planes.PlaneThroughPointNormal', bindings: { point: 'webAt.point', nx: '1.0', ny: '0.0', nz: '0.0' } },
    { name: 'up', class: 'Geometry.Planes.OffsetPlane', bindings: { plane: 'webPlane.plane', distance: '20 mm' } },
  ];
  const planes = [{ module: 'webPlane', origin: [0, 0, 0], normal: [1, 0, 0] }, { module: 'up', origin: [0.02, 0, 0], normal: [1, 0, 0] }];
  assert.deepEqual(describePlane('webPlane.plane', modules, planes), { name: 'webPlane', text: 'through webAt, square to +X' });
  assert.deepEqual(describePlane('up.plane', modules, planes), { name: 'up', text: '20 mm from webPlane, square to +X' });
  assert.deepEqual(describePlane('Origin.XZ', modules, planes), { name: 'XZ plane', text: 'the front plane (XZ) through the origin' });
});

test('a sketch a feature reads through a list, a loop or a named value is used; one only put in a list is not', async () => {
  const { sketchUsed } = await import('./src/sketchProfiles.js');
  const source = `module Geometry.Sketches.Sketch one; module Geometry.Sketches.Sketch two; module Geometry.Sketches.Sketch loose; module Geometry.Sketches.Sketch noted; module Geometry.Sketches.Sketch based;
    let List<ClosedProfile> outlines = [one.profile];   // noted.profile is not used here
    let List<ClosedProfile> rings = []; append two.profile to rings;
    let List<ClosedProfile> never = [loose.profile];
    let Plane ground = based.plane;
    for each i in range(1) { module Geometry.Solids.ExtrudeClosedProfile housing; housing.profile = outlines[i]; housing.plane = ground; }
    for each ring in rings { module Geometry.Solids.ExtrudeClosedProfile disc; disc.profile = ring; }`;
  const used = name => sketchUsed(name, [], source);
  assert.deepEqual(['one', 'two', 'loose', 'noted', 'based'].map(used), [true, true, false, false, false]);
  assert.equal(displayOf('one', [], {}, source).shown, false);
  assert.equal(displayOf('one', [], { shown: true }, source).shown, true, 'Show in the Browser still shows it');
  assert.equal(displayOf('loose', [], {}, source).shown, true);
});
