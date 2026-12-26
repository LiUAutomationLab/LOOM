// Design-tools audit round 3 (2026-12-09): the part-feature rows closed in round 3.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { endControls, operationChoices, operationValues, operationWord } from './src/featureGuide.js';
import { rowShown } from './src/extrudeGroups.js';
import { readSource } from './testSource.mjs';

const source = name => readSource(new URL(`./src/${name}`, import.meta.url), 'utf8');
const OPERATION = { name: 'operation', type: 'String', domain: { options: ['new', 'join', 'cut', 'intersect'] } };

// Audit PF-001 (round 3): the operation is a choice of the Extrude panel, not only the Cut button
test('Extrude offers New, Join, Cut and Intersect in its panel; a new/join class keeps its Merge tick', () => {
  assert.deepEqual(operationChoices([OPERATION]).map(choice => choice.label), ['New body', 'Join', 'Cut', 'Intersect']);
  assert.deepEqual(operationChoices([{ name: 'operation', domain: { options: ['new', 'join'] } }]), []);
  assert.equal(endControls([OPERATION]).merge, 'operation');
  assert.equal(operationWord(''), 'new');
  assert.equal(operationWord('"cut"'), 'cut');
  assert.deepEqual(operationValues({ operation: '"new"', targets: '' }, 'cut', 'block.solid'), { operation: '"cut"', targets: '[block.solid]' });
  assert.deepEqual(operationValues({ operation: '"cut"', targets: '[block.solid]' }, 'new', 'block.solid'), { operation: '"new"', targets: '' });
  assert.deepEqual(operationValues({ operation: '"join"', targets: '[a.solid]' }, 'cut', 'b.solid'), { operation: '"cut"', targets: '[a.solid]' });
  const form = source('ModuleForm.jsx');
  assert.match(form, /aria-label="Operation"/);
  assert.match(form, /controls\.merge && !operationChoices\(info\.parameters \|\| \[\]\)\.length && <label className="mf-merge"/);
});

test('depthFrom shows in the From group only for a start plane', () => {
  const valueOf = values => name => values[name] ?? '';
  assert.equal(rowShown('Geometry.Solids.Extrude', 'depthFrom', valueOf({ from: '"plane"' }), new Set()), true);
  assert.equal(rowShown('Geometry.Solids.Extrude', 'depthFrom', valueOf({ from: '"offset"' }), new Set()), false);
  const mt = readSource(new URL('../model_library/Standard Library/Geometry/06Solids/Extrude.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter String depthFrom domain \["sketch plane", "start"\] default "sketch plane";/);   // the default keeps older files as they built
});

// Audit PF-007 (round 3): Multiple radius switches the class in the edit panel too, sent as module.edit class
test('the edit panel switches a fillet between one radius and a radius per edge', async () => {
  const { editClassParam, switchedEdit } = await import('./src/multiRadius.js');
  const editing = { name: 'fillet', class: 'Geometry.Operations.FilletEdges', bindings: { radius: '2 mm', at: '[Pick(0 mm, 0 mm, 0 mm, 1, 0, 0)]' } };
  const many = switchedEdit(editing, 'Geometry.Operations.FilletMultiRadius', { ...editing.bindings, radii: '[2 mm]' });
  assert.equal(many.class, 'Geometry.Operations.FilletMultiRadius');
  assert.equal(many.replaces, 'Geometry.Operations.FilletEdges');
  assert.deepEqual(many.bindings, editing.bindings);                   // the file's bindings: only what changes is sent
  assert.equal(many.startValues.radii, '[2 mm]');
  assert.deepEqual(editClassParam(many), { class: 'Geometry.Operations.FilletMultiRadius' });
  const back = switchedEdit(many, 'Geometry.Operations.FilletEdges', many.startValues);
  assert.equal(back.replaces, undefined);
  assert.deepEqual(editClassParam(back), {});
  const tree = source('BrowserTree.jsx'), form = source('ModuleForm.jsx');
  assert.match(tree, /onKind=\{radiusToggleFor\(editing\.class\) \? \(cls, values\) => setEditing\(switchedEdit\(editing, cls, values\)\)/);
  assert.match(tree, /panelTools\.run\('module\.edit', \{ name: editing\.name, bindings, \.\.\.editClassParam\(editing\)/);
  assert.match(form, /\{onKind && radiusToggleFor\(module\.class\) && /);       // not only when inserting
  assert.match(form, /useState\(module\.startValues \|\| module\.bindings \|\| \{\}\)/);
});

// Audit PF-022 (round 3): an empty region of the sketch is a click target for Selected contours
test('the Regions row takes clicks on the sketch plane, even where nothing is drawn under them', async () => {
  const { rayOnPlane, regionPlaneFor } = await import('./src/regionPick.js');
  const trace = [{ instance_path: 'Model.sketch_1', outputs: { plane: { origin: [0, 0, 0.01], normal: [0, 0, 1] } } }];
  const values = { profile: 'sketch_1.profile', plane: 'sketch_1.plane' };
  assert.deepEqual(regionPlaneFor('Geometry.Solids.Extrude', 'contours', values, trace), { origin: [0, 0, 0.01], normal: [0, 0, 1] });
  assert.equal(regionPlaneFor('Geometry.Solids.Extrude', 'at', values, trace), null);              // other rows land on faces as before
  assert.equal(regionPlaneFor('Geometry.Solids.Extrude', 'contours', { profile: 'other.profile' }, trace), null);
  assert.deepEqual(rayOnPlane([0.005, 0.002, 0.1], [0, 0, -1], { origin: [0, 0, 0.01], normal: [0, 0, 1] }).map(v => Math.round(v * 1e6)), [5000, 2000, 10000]);
  assert.equal(rayOnPlane([0, 0, 0.1], [1, 0, 0], { origin: [0, 0, 0], normal: [0, 0, 1] }), null);   // along the plane
  assert.equal(rayOnPlane([0, 0, 0.1], [0, 0, 1], { origin: [0, 0, 0], normal: [0, 0, 1] }), null);   // behind the eye
  const view = source('ThreeWireframe.jsx'), form = source('ModuleForm.jsx');
  assert.match(view, /pickPlane = pointPick \? event\.detail\?\.plane \|\| null : null/);
  assert.match(view, /return at \? \{ kind: 'region', hit: null, scene: toThreePoint\(at\), point: at, direction: pickPlane\.normal \} : null/);
  assert.match(form, /plane: regionPlaneFor\(module\.class, pickTarget\.name, values, window\.mtGuideTrace\)/);
});

// Audit PF-026 (round 3): a hole's edge distances drawn as dimensions in the 3D view while the panel is open
test('the edge distances of a hole become dimension lines from each edge to its centre', async () => {
  const { edgeDimensionLines, hasEdgeDims } = await import('./src/edgeDims.js');
  // a plate's top face (normal +Z); edges along X at y = 0 and along Y at x = 0; the hole clicked near (12, 9)
  const values = { at: '[Pick(12 mm, 9 mm, 5 mm, 0, 0, 1)]', edgeAt: '[Pick(30 mm, 0 mm, 5 mm, 1, 0, 0), Pick(0 mm, 20 mm, 5 mm, 0, 1, 0)]', edgeDistances: '[8 mm, 15 mm]' };
  const lines = edgeDimensionLines(values, { units: 'mm' });
  const mm = point => point.map(v => Math.round(v * 1e6) / 1e3);
  assert.equal(lines.length, 2);
  assert.deepEqual(mm(lines[0].to), [15, 8, 5]);          // 8 mm in from the X edge, 15 mm in from the Y edge
  assert.deepEqual(mm(lines[0].from), [15, 0, 5]);        // square onto the first edge
  assert.deepEqual(mm(lines[1].from), [0, 8, 5]);
  assert.deepEqual(lines.map(line => line.label), ['8 mm', '15 mm']);
  assert.deepEqual(edgeDimensionLines({ ...values, edgeDistances: '[8 mm]' }), []);                 // not complete yet: nothing drawn
  assert.deepEqual(edgeDimensionLines({ ...values, edgeAt: '[Pick(30 mm, 0 mm, 5 mm, 1, 0, 0), Pick(0 mm, 20 mm, 5 mm, 1, 0, 0)]' }), []);   // parallel edges
  assert.equal(edgeDimensionLines({ ...values, edgeDistances: '[8, 15]' }, { units: 'mm' })[0].value, 0.008);   // a bare number in the document's unit
  assert.equal(hasEdgeDims([{ name: 'edgeAt' }, { name: 'edgeDistances' }]), true);
  assert.equal(hasEdgeDims([{ name: 'at' }]), false);
  const view = source('ThreeWireframe.jsx'), form = source('ModuleForm.jsx');
  assert.match(view, /attachViewDimensions\(\{ container, place: at => toPixels\(toThreePoint\(at\)\), wake \}\)/);
  assert.match(view, /viewDimensions\.draw\(\)/);
  assert.match(form, /new CustomEvent\('mt-view-dimensions', \{ detail: \{ items: JSON\.parse\(edgeDimsKey\) \} \}\)/);
});

// Audit PF-027 (round 3): the faces a failed shell names are lit in the 3D view
test('a failed shell lights the faces it names', async () => {
  const { namedFacePoints, nearestTriangle } = await import('./src/faceMarks.js');
  const text = 'Shell wall 0.006 is too thick. These faces are curved more tightly than the wall is thick, so their offset folds over: face 1 at (-5, 0, 10) mm, radius 5 mm; face 4 at (0.5, -2.25, 1e-03) mm, radius 3 mm. Make the wall thinner';
  assert.deepEqual(namedFacePoints(text).map(point => point.map(v => Math.round(v * 1e7) / 1e4)), [[-5, 0, 10], [0.5, -2.25, 0.001]]);
  assert.deepEqual(namedFacePoints('Extrusion requires a nonzero distance'), []);
  // two triangles: the point lies on the second
  const positions = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 5, 1, 0, 5, 0, 1, 5], corners = [0, 1, 2, 3, 4, 5];
  const centroid = (a, b, c) => [0, 1, 2].map(i => (a[i] + b[i] + c[i]) / 3);     // a stand-in for THREE's closest point, enough here
  assert.equal(nearestTriangle(positions, corners, [0.3, 0.3, 5], centroid).faceIndex, 1);
  const view = source('ThreeWireframe.jsx'), form = source('ModuleForm.jsx');
  assert.match(view, /window\.addEventListener\('mt-warn-faces', onWarnFaces\)/);
  assert.match(view, /buildGlow\(\{ kind: 'face', hit: best \}, warnFaceMaterial, null\)/);
  assert.match(form, /namedFacePoints\(error \|\| previewError\)/);
});

// Audit PF-006 (round 3): Hole Wizard favourites and pipe threads
test('a hole saved as a favourite applies its type settings again, not its positions', async () => {
  const fav = await import('./src/holeFavourites.js');
  const memory = new Map(), storage = { getItem: key => memory.get(key) ?? null, setItem: (key, value) => memory.set(key, value) };
  const panel = { solid: 'plate.solid', at: 'Pick(1 mm, 2 mm, 3 mm, 0, 0, 1)', kind: '"tapped"', size: '"M8"', depth: '12 mm', fit: '' };
  let list = fav.saveFavourite('M8 tapped 12', panel, storage);
  assert.deepEqual(list, [{ name: 'M8 tapped 12', values: { kind: '"tapped"', size: '"M8"', depth: '12 mm' } }]);
  list = fav.saveFavourite('NPT', { kind: '"tapped"', pipeThread: '"NPT 1/4"' }, storage);
  assert.equal(fav.readFavourites(storage).length, 2);
  const applied = fav.applyFavourite({ solid: 'other.solid', at: 'Pick(5 mm, 5 mm, 5 mm, 0, 0, 1)', kind: '"counterbore"', depth: '4 mm' }, list[0]);
  assert.deepEqual(applied, { solid: 'other.solid', at: 'Pick(5 mm, 5 mm, 5 mm, 0, 0, 1)', kind: '"tapped"', size: '"M8"', depth: '12 mm' });
  assert.equal(fav.applyFavourite({ size: '"M5"', depth: '3 mm' }, list[1]).depth, '');        // a row the favourite does not hold goes back to the default
  assert.equal(fav.removeFavourite('NPT', storage).length, 1);
  assert.deepEqual(fav.readFavourites({ getItem: () => 'not json' }), []);
  assert.equal(fav.takesFavourites('Geometry.Hardware.HoleWizard'), true);
  assert.equal(fav.takesFavourites('Geometry.Hardware.IsoHoleSeries'), true);
  assert.equal(fav.takesFavourites('Geometry.Operations.HoleAtPoints'), false);
  assert.match(source('ModuleForm.jsx'), /takesFavourites\(module\.class\) && <HoleFavourites values=\{values\} onValues=\{setValues\} \/>/);
  const { groupOfRow } = await import('./src/extrudeGroups.js');
  assert.equal(groupOfRow('Geometry.Hardware.HoleWizard', 'pipeThread')?.id, 'type');      // the pipe thread sits in the Type group
});
