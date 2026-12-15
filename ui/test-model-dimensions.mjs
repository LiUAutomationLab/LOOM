// audit DM-102, 103, 105, 106, 108: the sizes of the model drawn on it, every size of a step on its card, and the faces whose drag changes a size
import test from 'node:test';
import assert from 'node:assert/strict';
import { modelDimensionItems, schemeLabel, sizeLines, sketchesShown, stepInputs } from './src/modelDimensions.js';
import { featureDragEdit, featurePillRows, pillEditBindings } from './src/instant3d.js';
import { sketchDrawing } from './src/sketchProfiles.js';

const P = (...c) => ({ coordinates: c }), mm = { units: 'mm', decimals: 2 }, near = (a, b) => assert.ok(a.every((c, i) => Math.abs(c - b[i]) < 1e-9), `${a} is not ${b}`);
const BOX = { name: 'box', class: 'Geometry.Solids.Box', bindings: { corner: 'o.point', sizeX: 'inputs.w', sizeY: '30 mm', sizeZ: '10 mm' } };
const TRACE = [{ instance_path: 'make_output', class: 'X', inputs: {} }, { instance_path: 'make_output.box', class: 'Geometry.Solids.Box', inputs: { corner: P(0.01, 0, 0), sizeX: 0.04, sizeY: 0.03, sizeZ: 0.01, anchor: 'corner' } },
  { instance_path: 'make_output.box.inner', class: 'Point', inputs: {} }];

test('size lines stand where the sizes are', () => {
  assert.deepEqual(Object.keys(stepInputs(TRACE)), ['box']);
  const rows = sizeLines('Box', TRACE[1].inputs);
  near(rows[0].from, [0.01, 0, 0]); near(rows[0].to, [0.05, 0, 0]);
  const pin = sizeLines('CylinderAt', { base: P(0, 0, 0), direction: 'X', height: 0.02, radius: 0.005, diameter: 0.012 });
  near(pin[0].to, [0.02, 0, 0]); assert.equal(pin[1].field, 'diameter'); assert.ok(Math.abs(pin[1].value - 0.012) < 1e-12);
  const profile = { points: [P(0, 0, 0)] }, plane = { normal: [0, 0, 1] };
  near(sizeLines('Extrude', { profile, plane, distance: 0.02, end: 'blind', flip: true, from: 'sketch plane' })[0].to, [0, 0, -0.02]);
  near(sizeLines('Extrude', { profile, plane, distance: 0.02, end: 'mid plane', from: 'sketch plane' })[0].from, [0, 0, -0.01]);
  assert.deepEqual(sizeLines('Extrude', { profile, plane, distance: 0.02, end: 'through all', from: 'sketch plane' }), []);      // its distance is not used
  assert.deepEqual(sizeLines('Loft', {}), []);
});
test('all, the selected feature, or none; a parameter by its name and tolerance', () => {
  const given = { modules: [BOX], trace: TRACE, parameters: [{ name: 'w', default: '40 mm', tolerance: 'H7' }], display: mm };
  assert.deepEqual(modelDimensionItems({ ...given, mode: 'all' }).map(row => row.label), ['w = 40 mm H7', '30 mm', '10 mm']);
  assert.equal(modelDimensionItems({ ...given, mode: 'feature', selected: 'other' }).length, 0);
  assert.equal(modelDimensionItems({ ...given, mode: 'none' }).length, 0);
  const sk = { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: {} }, ex = { name: 'ex', class: 'Geometry.Solids.Extrude', bindings: { profile: 'sk.profile' } };
  assert.deepEqual(sketchesShown([sk, ex], 'feature', 'ex').map(row => row.name), ['sk']);
});
test('a sketch length is a line between its two ends', () => {
  const module = { name: 'sk', bindings: { entities: '["point a 0mm 0mm", "point b 40mm 10mm", "dim dx a b #0 pre:2X"]', dimensions: '[40 mm]' } };
  const made = sketchDrawing(module, { origin: [0, 0, 0], normal: [0, 0, 1] }, { points: { a: [0, 0], b: [0.04, 0.01] }, samples: {} }, [], mm);
  near(made.lengths[0].to, [0.04, 0, 0]); assert.equal(made.lengths[0].label, '2X 40 mm');
});

const SKETCH = { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { entities: '["point a 0mm 0mm", "rectangle r a 60mm 30mm round 4mm", "circle c a 6mm", "circle d a 5mm", "dim radius d #0", "dim dx a r.p2 60mm", "dim angle l1 30"]', dimensions: '[inputs.t]' } };
test('every size of a sketch has a pill, also one written in a statement', () => {
  const rows = featurePillRows(SKETCH, [], [SKETCH], [{ name: 't', default: '5 mm', users: ['sk', 'ex'] }]);
  assert.deepEqual(rows.map(row => [row.label, row.text]), [['rectangle r width', '60mm'], ['rectangle r height', '30mm'], ['rectangle r round', '4mm'], ['circle c radius', '6mm'], ['radius d', '5 mm'], ['dx a r.p2', '60mm'], ['angle l1', '30']]);
  const edit = pillEditBindings(rows[1], '35', [SKETCH], 'mm');
  assert.match(edit.bindings.entities, /"rectangle r a 60mm 35mm round 4mm"/);
  assert.match(edit.bindings.entities, /"circle c a 6mm"/);
  assert.match(pillEditBindings(rows[6], '45', [SKETCH], 'mm').bindings.entities, /"dim angle l1 45"/);
  assert.match(pillEditBindings(rows[0], 'inputs.t', [SKETCH], 'mm').refused, /plain number/);
});
test('a size a parameter gives is shown with its value and changed in the parameter', () => {
  const rows = featurePillRows(BOX, [{ name: 'sizeX', type: 'Length' }], [BOX], [{ name: 'w', default: '40 mm', users: ['box', 'lid'] }]);
  assert.deepEqual([rows[0].parameter, rows[0].text, rows[0].editable, rows[0].others], ['w', '40 mm', true, ['lid']]);
  assert.deepEqual(pillEditBindings(rows[0], '45', [BOX], 'mm'), { parameter: 'w', default: '45 mm' });
  assert.equal(featurePillRows(BOX, [{ name: 'sizeX', type: 'Length' }], [BOX], [{ name: 'w', default: 'configuration.h / 2', users: ['box'] }])[0].editable, false);
});
test('dragging a side of a box, the end or wall of a cylinder and the wall of a hole', () => {
  const drag = (direction, metres, more = {}) => ({ point: [0, 0, 0], direction, metres, ...more });
  assert.deepEqual(featureDragEdit(BOX, null, drag([0, 1, 0], 0.005), mm).bindings, { sizeY: '35 mm' });
  assert.match(featureDragEdit(BOX, null, drag([1, 0, 0], 0.005), mm).refused, /inputs\.w/);
  assert.equal(featureDragEdit(BOX, null, drag([0, -1, 0], 0.005), mm), null);      // the side at the corner: a Press pull
  const middle = { ...BOX, bindings: { ...BOX.bindings, anchor: '"centre"' } };
  assert.deepEqual(featureDragEdit(middle, null, drag([0, -1, 0], 0.005), mm).bindings, { sizeY: '40 mm' });
  const pin = { name: 'pin', class: 'Geometry.Solids.CylinderAt', bindings: { base: 'p.point', height: '20 mm', radius: '5 mm' } };
  assert.deepEqual(featureDragEdit(pin, null, drag([0, 0, 1], 0.002), mm).bindings, { height: '22 mm' });
  assert.deepEqual(featureDragEdit(pin, null, drag([1, 0, 0], 0.002, { round: true }), mm).bindings, { radius: '7 mm' });
  const hole = { name: 'hole', class: 'Geometry.Operations.HoleAtPoints', bindings: { diameter: '6 mm' } };
  assert.deepEqual(featureDragEdit(hole, null, drag([1, 0, 0], -0.001, { round: true }), mm).bindings, { diameter: '8 mm' });      // pulled into the material: a bigger hole
  assert.match(featureDragEdit(hole, null, drag([1, 0, 0], 0.004, { round: true }), mm).refused, /zero or less/);
});
test('a measurement can be kept on the model, on one body or between two parts (DM-121, DM-131)', async () => {
  const { keptMeasurement } = await import('./src/keepMeasurement.js');
  const a = { solid: 'box.solid', point: [0, 0, 0], way: [1, 0, 0] }, b = { solid: 'lid.solid', point: [0.04, 0, 0] };
  const face = { kind: 'face', normal: [-1, 0, 0] }, corner = { kind: 'vertex', point_m: [0.04, 0, 0] };
  assert.deepEqual(keptMeasurement([a, b], [face, corner]).bindings, { solid: 'box.solid', of: '"face"', at: '[Pick(0, 0, 0, -1, 0, 0)]', otherOf: '"corner"', other: 'lid.solid', otherAt: '[Pick(0.04, 0, 0)]' });
  assert.equal(keptMeasurement([a, { ...b, solid: 'box.solid' }], [face, corner]).bindings.at, '[Pick(0, 0, 0, -1, 0, 0), Pick(0.04, 0, 0)]');
  assert.match(keptMeasurement([a, b], [face, corner], { project: 'xy' }).problem, /can be kept/);
  assert.match(keptMeasurement([{ ...a, solid: '' }], [face]).problem, /own file/);
  const trace = [{ instance_path: 'make_output.m1', class: 'MeasuredValue', inputs: {}, outputs: { start: P(0, 0, 0), end: P(0.04, 0, 0), distance: 0.04 } }];
  assert.deepEqual(modelDimensionItems({ modules: [{ name: 'm1', bindings: {} }], trace, display: mm, mode: 'none' }).map(row => row.label), ['(40 mm)']);
});
test('a face whose size is a parameter offers to change the parameter (DM-112)', async () => {
  const { parameterDrag } = await import('./src/instant3d.js');
  const found = parameterDrag(BOX, null, { direction: [1, 0, 0], metres: 0.005 }, [{ name: 'w', default: '40 mm', users: ['box', 'lid'] }], mm);
  assert.deepEqual([found.name, found.value], ['w', '45 mm']); assert.match(found.message, /lid uses it too/);
  assert.equal(parameterDrag(BOX, null, { direction: [1, 0, 0], metres: 0.005 }, [{ name: 'w', default: 'configuration.h * 2' }], mm), null);
});
test('a mate\'s offset and angle are drawn where the build put the part (DM-130)', () => {
  const build = { kind: 'mate', to_origin: [0.01, 0.01, 0.01], to_axis: [0, 0, 1], offset: 0.005 };
  const rows = sizeLines('RigidJoint', { offset: 0.005, angle: Math.PI / 6, toFrame: 'parent' }, { solid: { build } });
  near(rows[0].to, [0.01, 0.01, 0.015]); assert.equal(rows[0].field, 'offset'); assert.equal(rows[1].angle, true);
  const trace = [{ instance_path: 'make_output.j', class: 'RigidJoint', inputs: { offset: 0, angle: Math.PI / 6 }, outputs: { solid: { build: { ...build, offset: 0 } } } }];
  assert.deepEqual(modelDimensionItems({ modules: [{ name: 'j', bindings: {} }], trace, display: mm, mode: 'all' }).map(row => row.label), ['30°']);
});

test('the notes on the model: hole callouts counted once, datums, frames and finishes, each with its own switch', async () => {
  const { modelNoteItems } = await import('./src/modelDimensions.js');
  const mesh = { vertices: [0, 0, 0, 0.1, 0, 0], holes: [1, 2].map(x => ({ callout: 'M6x1 tapped through', position: [x / 100, 0, 0.01], direction: [0, 0, -1] })),
    face_marks: [{ kind: 'datum', text: 'A', point: [0, 0, 0], facing: [0, 0, -1] }, { kind: 'finish', text: 'Ra 0.8', process: 'ground', point: [0, 0, 0], facing: [1, 0, 0] }] };
  assert.deepEqual(modelNoteItems([mesh], { holes: true }).map(row => row.label), ['2x M6x1 tapped through']);
  assert.deepEqual(modelNoteItems([mesh], { tolerances: true }).map(row => row.label), ['[A]']);
  assert.deepEqual(modelNoteItems([mesh], { finishes: true }).map(row => row.label), ['\u221a Ra 0.8 ground']);
  assert.deepEqual(modelNoteItems([mesh], {}), []);
});

test('the limits of a slider are drawn from the least to the most it may slide (DM-129)', async () => {
  const { sizeLines, sizeLabel } = await import('./src/modelDimensions.js');
  const outputs = { solid: { build: { kind: 'mate', to_origin: [0, 0, 0], to_axis: [0, 0, 1], offset: 0.01 } } };
  const row = sizeLines('SliderJoint', { offset: 0.01, offsetMin: 0, offsetMax: 0.05 }, outputs).find(item => item.range);
  assert.deepEqual([row.from, row.to], [[0, 0, 0], [0, 0, 0.05]]);
  assert.equal(sizeLabel(row, null, [], { units: 'mm', decimals: 2 }), '0 mm to 50 mm');
  assert.equal(sizeLines('SliderJoint', { offset: 0.01, offsetMin: -1000, offsetMax: 1000 }, outputs).some(item => item.range), false);
});

test('a fillet, a part-turn revolve and a shell follow a drag of their own face (DM-108)', async () => {
  const { builtDrag, faceAtStop, keepOnFace } = await import('./src/dragRules.js');
  const at = (p, d) => ({ coordinates: p, direction: d }), h = Math.SQRT1_2, r = 0.002, close = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);
  // an outer corner along x at y = 0, z = 0 (the part is at y > 0, z < 0): the middle of the round is at y = r, z = -r
  const outer = { radius: r, at: [at([0.03, 0, 0], [1, 0, 0])] }, mid = [0.01, r - r * h, -r + r * h], n = [0, -h, h];
  const to = size => (r - size) * (Math.SQRT2 - 1);      // how far the face goes out when the radius becomes `size`
  close(builtDrag('FilletEdges', outer, { point: mid, direction: n, metres: to(0.001) }).value, 0.001);
  close(builtDrag('FilletEdges', outer, { point: mid, direction: n, metres: to(0.003) }).value, 0.003);
  assert.match(builtDrag('FilletEdges', outer, { point: mid, direction: n, metres: 0.001 }).refused, /zero/);
  // an inner corner: the same place, the part on the other side, so the face looks to the middle of the round
  close(builtDrag('FilletEdges', outer, { point: mid, direction: n.map(c => -c), metres: -to(0.003) }).value, 0.003);
  assert.equal(builtDrag('FilletEdges', { radius: r, at: [] }, { point: mid, direction: n, metres: 0.001 }), null);
  const turn = { angle: Math.PI / 2, axis: { startPoint: P(0, 0, 0), endPoint: P(0, 0, 1) } };
  close(builtDrag('RevolveProfile', turn, { point: [0, 0.1, 0], direction: [-1, 0, 0], metres: 0.1 }).value, Math.PI * 3 / 4);
  const start = { point: [0.1, 0, 0], direction: [0, -1, 0], metres: 0.1 }, first = builtDrag('RevolveProfile', turn, start);      // the start face: the angle the other way
  assert.equal(first.field, 'angle2'); close(first.value, Math.PI / 4);
  close(builtDrag('RevolveProfile', { ...turn, angle2: Math.PI / 4 }, { ...start, point: [h / 10, -h / 10, 0], direction: [-h, -h, 0], metres: -0.1 }).value, 0);
  assert.match(builtDrag('RevolveProfile', turn, { ...start, metres: -0.01 }).refused, /start face/);
  close(builtDrag('RevolveProfile', { ...turn, angle: Math.PI, symmetric: true }, { point: [0, 0.1, 0], direction: [-1, 0, 0], metres: -0.1 }).value, Math.PI / 2);      // half each way: both ends move
  assert.equal(builtDrag('RevolveProfile', { ...turn, upToFaceAt: [P(0, 1, 0)] }, start), null);
  assert.equal(builtDrag('RevolveCut', turn, { ...start, direction: [0, 1, 0] }), null);      // a cut has no second angle
  const shell = { thickness: 0.002, side: 'inside', at: [at([0, 0, 0.02], [0, 0, 1])], solid: { bounds: [0, 0, 0, 0.05, 0.05, 0.02] } };
  close(builtDrag('ShellSolid', shell, { point: [0.002, 0.02, 0.01], direction: [1, 0, 0], metres: 0.001 }).value, 0.003);
  assert.equal(builtDrag('ShellSolid', shell, { point: [0.001, 0.02, 0.02], direction: [0, 0, 1], metres: 0.001 }), null);      // the rim
  assert.deepEqual(featureDragEdit({ name: 'f', class: 'Geometry.Operations.FilletEdges', bindings: { radius: '2 mm' } }, null, { point: mid, direction: n, metres: to(0.003) }, { ...mm, built: outer }).bindings, { radius: '3 mm' });
  const face = faceAtStop([[0, 0, 0.01, 1, 0, 0.01, 0, 1, 0.01, 0, 0, 0.02, 3, 0, 0.02, 0, 3, 0.02]], [0, 0, 0], [0, 0, 1], 0.02);
  assert.equal(face.triangle, 1); near(face.point, [1, 1, 0.02]);
  const a = { name: 'a', class: 'Geometry.Solids.Box', bindings: {} }, e = { name: 'e', class: 'Geometry.Solids.Extrude', bindings: {} }, late = { name: 'z', class: 'Geometry.Solids.Box', bindings: { corner: 'e.point' } };
  const kept = keepOnFace(e, 'distance', 'a', { point: [0, 0, 0.02], direction: [0, 0, 1] }, [a, e, late]);
  assert.equal(kept.end, '"up to face"'); assert.equal(kept.upTo, '[a.solid]'); assert.match(kept.at, /^\[Pick\(/);
  assert.equal(keepOnFace(e, 'distance', 'z', { point: [0, 0, 0], direction: [0, 0, 1] }, [a, e, late]), null);
});
test('every size of a sketch has a line, and a click on it opens that size (DM-102, DM-105)', async () => {
  const { sketchSizeLines } = await import('./src/sketchSizeLines.js');
  const module = { name: 'sk', bindings: { entities: '["point o 0mm 0mm", "rectangle r o #0 40mm", "fillet f r.p3 8mm", "circle c o 6mm"]', dimensions: '[inputs.w]' } };
  const solved = { points: { o: [0, 0] }, samples: { 'r.s1': [[0, 0], [0.06, 0]], 'r.s2': [[0.06, 0], [0.06, 0.032]], 'r.s3': [[0.052, 0.04], [0, 0.04]], 'r.s4': [[0, 0.04], [0, 0]], f: [[0.06, 0.032], [0.058, 0.038], [0.052, 0.04]], c: Array.from({ length: 73 }, (_, k) => [0.006 * Math.cos(k * Math.PI / 36), 0.006 * Math.sin(k * Math.PI / 36)]) } };
  const rows = sketchSizeLines(module, solved, [{ name: 'w', default: '60 mm' }], mm);
  assert.deepEqual(rows.map(row => [row.key, row.label]), [['s:dimensions:0', 'w = 60 mm'], ['e:1:4', '40 mm'], ['e:2:3', 'R 8 mm'], ['e:3:3', 'R 6 mm']]);
  assert.ok(rows[1].to[1] === 0.04 && rows[1].from[1] === 0, `${rows[1].from} ${rows[1].to}`);
});
test('the distance of a Mate stands between the two faces, where the part ended up (DM-130)', () => {
  const held = (x, id = 'a') => ({ id, at: [x, 0, 0.018], target_axis: [0, 0, -1] }), inputs = { kind: 'distance', distance: 0.008, flip: false };
  const row = sizeLines('Constrain', inputs, { solid: { mated: [held(0.1)] } })[0];
  near(row.from, [0.1, 0, 0.01]); near(row.to, [0.1, 0, 0.018]);
  const trace = [{ instance_path: 'm.seat', class: 'X.Constrain', inputs, outputs: { solid: { mated: [held(0.1)] } } }, { instance_path: 'm.side', class: 'X.Constrain', inputs: { kind: 'coincident' }, outputs: { solid: { mated: [held(0.02), held(0, 'b')] } } }];
  const items = modelDimensionItems({ modules: [{ name: 'seat', bindings: { distance: 'inputs.gap' } }], trace, parameters: [{ name: 'gap', default: '8 mm' }], display: mm, mode: 'all' });
  near(items[0].to, [0.02, 0, 0.018]); assert.equal(items[0].label, 'gap = 8 mm');
});

test('a size the drawing engine asks for keeps its tolerance in mm, and a plain one follows the units on screen (DM-146)', () => {
  assert.equal(schemeLabel({ from: [0, 0, 0], to: [0.06, 0, 0], label: '60 ±0.1' }, { units: 'in', decimals: 2 }), '60 ±0.1 mm');
  assert.match(schemeLabel({ from: [0, 0, 0], to: [0.0254, 0, 0], label: '25.4' }, { units: 'in', decimals: 2 }), /^1(\.00?)? ?in/);
});
