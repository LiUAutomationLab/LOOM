// Sizes, relations, rounded corners and places on a part in the 3D sketch editor (gap audit SK-108 to SK-111).
import test from 'node:test';
import assert from 'node:assert/strict';
import { freshName3D, readSketch3D, remove3D, sketch3DProblems, writeItem3D, writeSketch3D } from './src/sketch3d/sketch3dModel.js';
import { addLink3D, addRelation3D, addSize3D, compact3D, editSize3D, freedomText, holdPoint3D, labelOfSize, marks3D, measure3D, offers3D, ruled3D, ruleSaying, said3D, typeCoordinate, values3D, withAnswer3D } from './src/sketch3d/sketch3dRules.js';
import { click3D, delete3D, drag3D, drop3D, select3D, startSession3D, undo3D, withModel } from './src/sketch3d/sketch3dSession.js';
import { addDatum3D, datums3D, heldTo3D, partUnder } from './src/sketch3d/sketch3dDatums.js';
import { arcBetween, spreadMarks } from './src/sketch3d/sketch3dMarks.js';
import { measuredOnServer, pickOnPart3D, question3D } from './src/sketch3d/useSketch3DSolve.js';

const L = ['point a 0mm 0mm 0mm', 'point b 100mm 0mm 0mm', 'point c 100mm 50mm 0mm', 'line l1 a b', 'line l2 b c'];
const parameters = [{ name: 'reach', type: 'Length', value: 0.12, expression: '120 mm', default: '120 mm' }];
const labels = rows => rows.map(row => row.label);

test('every statement of the language reads and writes back the same', () => {
  const all = [...L.slice(0, 2), 'point c 100mm #0 0mm', 'point d 0mm 0mm 5mm fixed', 'line l1 a b', 'line l2 b c', 'arc k1 c d a', 'spline s1 a b c', 'corner q 0 0 faces 1 2 3', 'edge e1 0 4 faces 5 6', 'face g1 0 7', 'fix a', 'coincident a d',
    'online b g1', 'parallel l1 X', 'perpendicular l1 l2', 'equal l1 l2', 'midpoint b l2', 'tangent l2 k1', 'dim distance a b #1', 'dim dz a b #2', 'dim gap b g1 #3', 'dim radius k1 #4', 'dim angle l1 XY @0', 'dim corner l1 l2 @1', 'dim anglepts a b c @2', 'fillet f1 b #5', 'fillet f2 all #6'];
  const model = readSketch3D(all, { dims: ['50 mm'] });
  assert.deepEqual(writeSketch3D(model), all);
  assert.ok(!model.items.some(item => item.t === 'raw'));
  assert.deepEqual(model.items[2].at, [0.1, 0.05, 0]);      // a coordinate that is a size is drawn where the size puts it
  assert.equal(ruled3D(model), true);
  assert.equal(ruled3D(readSketch3D(L)), false);      // a plain path is drawn as it is written
});

test('the buttons fit what is selected', () => {
  const model = readSketch3D(L);
  assert.deepEqual(labels(offers3D(model, ['l1']).sizes), ['Length']);
  assert.deepEqual(labels(offers3D(model, ['l1']).relations), ['Along X', 'Along Y', 'Along Z']);
  assert.deepEqual(labels(offers3D(model, ['l1', 'l2']).relations), ['Parallel', 'Perpendicular', 'Collinear', 'Equal']);
  assert.equal(offers3D(model, ['l1', 'l2']).sizes[0].kind, 'corner');      // they share b: the angle inside the corner
  assert.equal(offers3D(model, ['l1', 'XY']).sizes[0].kind, 'angle');
  assert.deepEqual(labels(offers3D(model, ['b']).sizes), ['Corner radius']);
  assert.deepEqual(labels(offers3D(model, ['a']).sizes), []);      // an end is no corner
  assert.deepEqual(labels(offers3D(model, ['a', 'c']).sizes), ['Distance', 'Along X', 'Along Y', 'Along Z']);
  assert.deepEqual(labels(offers3D(model, ['c', 'XY']).relations), ['On XY']);
  assert.deepEqual(labels(offers3D(addRelation3D(model, offers3D(model, ['l1']).relations[0]), ['l1']).relations), ['Along Y', 'Along Z']);      // not twice
});

test('a typed size is a number, an expression or a named value, and is refused in words', () => {
  const row = offers3D(readSketch3D(L), ['l1']).sizes[0];
  const add = text => addSize3D(readSketch3D(L), row, text, parameters, freshName3D);
  assert.deepEqual(add('80').model.dims, ['80 mm']);
  assert.deepEqual(add('reach / 2').model.dims, ['inputs.reach / 2']);
  assert.deepEqual(add('wide = 80 mm').model.dims, ['wide = 80 mm']);
  assert.match(add('0').problem, /more than zero/);
  assert.match(add('blue').problem, /A size is like/);
  const made = add('80').model, item = made.items.at(-1);
  assert.equal(writeItem3D(item), 'dim distance a b #0');
  assert.equal(said3D(made, item), 'a, b 80 mm');
  const changed = editSize3D(made, item, 'reach', parameters).model;
  assert.deepEqual(changed.dims, ['inputs.reach']);
  assert.match(labelOfSize(changed, changed.items.at(-1), parameters), /^reach = 120/);
  assert.equal(values3D(changed, parameters).dimensions[0], 0.12);
  const angle = addSize3D(readSketch3D(L), { kind: 'corner', refs: ['l1', 'l2'] }, '100', [], freshName3D).model;
  assert.deepEqual(angle.angles, ['100 deg']);
  assert.match(addSize3D(readSketch3D(L), { kind: 'corner', refs: ['l1', 'l2'] }, '190', [], freshName3D).problem, /0 to 180/);
});

test('a coordinate takes a number, or a size that holds it', () => {
  const held = typeCoordinate(readSketch3D(L), 'b', 0, 'reach', parameters).model;
  assert.equal(writeSketch3D(held)[1], 'point b #0 0mm 0mm');
  assert.deepEqual([held.dims, held.items[1].at], [['inputs.reach'], [0.12, 0, 0]]);
  const back = typeCoordinate(held, 'b', 0, '90', parameters).model;
  assert.equal(writeSketch3D(back)[1], 'point b 90mm 0mm 0mm');
  assert.deepEqual(compact3D(back, writeItem3D).dimensions, []);      // the size nothing reads any more is not saved
});

test('what is measured is what the box starts with', () => {
  const model = readSketch3D(L), near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);
  near(measure3D(model, { kind: 'distance', refs: ['a', 'c'] }), Math.hypot(0.1, 0.05));
  near(measure3D(model, { kind: 'dy', refs: ['a', 'c'] }), 0.05);
  near(measure3D(model, { kind: 'corner', refs: ['l1', 'l2'] }), Math.PI / 2);
  near(measure3D(model, { kind: 'gap', refs: ['c', 'XZ'] }), 0.05);
  near(measure3D(model, { kind: 'gap', refs: ['c', 'l1'] }), 0.05);
  near(measure3D(model, { kind: 'angle', refs: ['l1', 'YZ'] }), Math.PI / 2);      // square to the plane
});

test('a point put on a part is held to it, with the part named once', () => {
  const s = startSession3D(L), base = 'base.solid', way = (a, b, c) => [a, b, c];
  const corner = { at: [0.1, 0, 0], picks: [{ at: [0.1, 0, 0], way: null, face: '' }, { at: [0.1, 0.01, 0.01], way: way(1, 0, 0), face: 'base' }, { at: [0.05, 0, 0.01], way: way(0, -1, 0), face: 'base' }, { at: [0.05, 0.01, 0], way: way(0, 0, -1), face: 'base' }] };
  let model = holdPoint3D(s.model, 'b', 'vertex', base, corner, freshName3D);
  assert.equal(writeSketch3D(model)[1], 'corner b 0 0 faces 1 2 3');
  const face = { at: [0.1, 0.05, 0], picks: [{ at: [0.1, 0.05, 0], way: way(0, 0, 1), face: 'base' }] };
  model = holdPoint3D(model, 'c', 'face', base, face, freshName3D);
  assert.deepEqual(writeSketch3D(model).slice(-2), ['face g1 0 4', 'online c g1']);
  const other = addLink3D(model, 'face', base, { at: [0, 0.02, 0], picks: [{ at: [0, 0.02, 0], way: way(0, 0, 1), face: 'base' }] }, freshName3D);
  assert.deepEqual([other[0] === model, other[1]], [true, 'g1']);      // the same flat face is not linked twice
  const out = compact3D(model, writeItem3D);
  assert.deepEqual(out.references, [base]);
  assert.equal(out.picks[1], 'Pick(100 mm, 10 mm, 10 mm, 1, 0, 0, "base")');
  const free = compact3D(remove3D(model, ['c']), writeItem3D);      // the point goes, and the face with it
  assert.ok(!free.entities.some(text => /^(face|online)/.test(text)));
  assert.equal(free.picks.length, 4);
  const halfway = holdPoint3D(readSketch3D(L), 'c', 'midpoint', base, { at: [0.1, 0.05, 0], middle: [0.1, 0.05, 0], picks: [{ at: [0.1, 0.05, 0], way: null, face: '' }] }, freshName3D);
  assert.equal(writeSketch3D(halfway).at(-1), 'midpoint c e1');
});

test('a drawn corner that is no corner of the part falls back to its edge or face', async () => {
  const asked = [], file = { path: 'A.mt', source: 'MT A {}' };
  const found = await pickOnPart3D('base.solid', [0, 0, 0], { kind: 'vertex' }, file, async body => { asked.push(body.click.kind); return { at: body.click.kind === 'corner' ? [0.02, 0, 0] : [0, 0, 0], picks: [] }; });
  assert.deepEqual([asked, found.kind, found.snap], [['corner', 'edge'], 'edge', 'edge']);
});

test('the question to the server carries the model only when a part is read', () => {
  const plain = question3D(readSketch3D([...L, 'dim distance a b #0'], { dims: ['80 mm'] }), [], { path: 'A.mt', source: 'MT A {}' });
  assert.deepEqual([plain.body.dimensions, 'source' in plain.body], [[0.08], false]);
  const held = question3D(readSketch3D(['corner a 0 0', ...L.slice(1)], { references: ['base.solid'], picks: ['Pick(0 mm, 0 mm, 0 mm)'] }), [], { path: 'A.mt', source: 'MT A {}' }, { c: [1, 2, 3] });
  assert.deepEqual([held.body.source, held.body.drag], ['MT A {}', { c: [1, 2, 3] }]);
  assert.equal(question3D(readSketch3D([...L, 'dim distance a b #0'], { dims: ['inputs.gone'] }), []).unread, 'inputs.gone');
});

test('the answer moves the points and says what is left', () => {
  const model = readSketch3D([...L, 'dim distance a b #0'], { dims: ['80 mm'] });
  const solved = withAnswer3D(model, { points: { a: [0, 0, 0], b: [0.08, 0, 0], c: [0.1, 0.05, 0] } });
  assert.deepEqual(solved.items[1].at, [0.08, 0, 0]);
  assert.equal(withAnswer3D(solved, { points: { b: [0.08, 0, 0] } }), solved);      // nothing moved: nothing to ask again
  assert.equal(freedomText(model, { solved: true, dof: 1, redundant: [] }).text, '1 degree free');
  assert.equal(freedomText(model, { solved: true, dof: 0, redundant: [] }).text, 'Fully defined');
  assert.equal(freedomText(model, { solved: false }).text, 'No solution');
  assert.equal(freedomText(readSketch3D(L), null).text, '9 degrees free');
  assert.equal(ruleSaying(model, 'dim distance a b #0'), model.items.at(-1));
});

test('Select takes lines, marks and axes; Delete takes a relation out; undo brings it back', () => {
  let s = startSession3D([...L, 'parallel l1 X']);
  s = click3D(s, { at: [0.05, 0, 0], edge: 'l1' });
  s = click3D(s, { at: [0.1, 0.02, 0], edge: 'l2' }, { shift: true });
  s = select3D(s, 'XY', true);
  assert.deepEqual(s.selected, ['l1', 'l2', 'XY']);
  s = click3D(s, { mark: s.model.items.at(-1) });
  assert.deepEqual(s.selected, []);
  s = delete3D(s);
  assert.ok(!writeSketch3D(s.model).includes('parallel l1 X'));
  assert.ok(writeSketch3D(undo3D(s).model).includes('parallel l1 X'));
});

test('removing a line takes its sizes and the rounded corner along', () => {
  const s = withModel(startSession3D(L), addSize3D(addRelation3D(readSketch3D(L), { word: 'parallel', refs: ['l2', 'Y'] }), { kind: 'fillet', refs: ['b'] }, '8', [], freshName3D).model);
  assert.deepEqual(writeSketch3D(remove3D(s.model, ['l2'])), L.slice(0, 4));
});

test('a fixed point stays under a drag; a point on a corner lets go', () => {
  const fixed = startSession3D([...L, 'fix b']);
  assert.equal(drag3D(fixed, 'b', [1, 1, 1]), fixed);
  const s = drop3D(startSession3D(['corner a 0 0', ...L.slice(1)], { lists: { references: ['base.solid'], picks: ['Pick(0 mm, 0 mm, 0 mm)'] } }), 'a', [0.01, 0, 0]);
  assert.equal(writeSketch3D(s.model)[0], 'point a 10mm 0mm 0mm');
});

test('a line may start at O and points made one by coincident join the path', () => {
  assert.deepEqual(sketch3DProblems(readSketch3D(['point a 10mm 0mm 0mm', 'line l1 O a'])), []);
  assert.deepEqual(sketch3DProblems(readSketch3D([...L.slice(0, 4), 'point d 100mm 1mm 0mm', 'line l2 d c', 'coincident b d'])), []);
});

test('marks stand at what they measure and side by side at one place', () => {
  const model = readSketch3D([...L, 'dim distance a b #0', 'dim corner l1 l2 @0', 'parallel l1 X', 'equal l1 l2', 'fillet f1 b #1'], { dims: ['100 mm', '8 mm'], angles: ['90 deg'] });
  const marks = marks3D(model, [], {}, [{ name: 'f1', at: 'b', run: [[0.09, 0, 0], [0.097, 0.003, 0], [0.1, 0.01, 0]] }]);
  assert.deepEqual(marks.filter(mark => mark.kind === 'size').map(mark => mark.text), ['100 mm', '90°', 'R 8 mm']);
  assert.deepEqual(marks[0].at, [0.05, 0, 0]);
  assert.deepEqual(marks.at(-1).at, [0.097, 0.003, 0]);
  assert.equal(marks[1].rays.length, 2);
  const places = spreadMarks(marks), relations = marks.map((mark, index) => [mark, places[index]]).filter(([mark]) => mark.kind === 'relation');
  assert.deepEqual(relations.map(([mark]) => mark.icon), ['parallel', 'equal', 'equal']);
  assert.notDeepEqual(relations[0][1], relations[1][1]);      // both at the middle of l1
  const arc = arcBetween([0, 0, 0], [[1, 0, 0], [0, 1, 0]], 2);
  assert.ok(arc.every(p => Math.abs(Math.hypot(...p) - 2) < 1e-12));
});

test('the later forms read and write back the same, and measured sizes take no value', () => {
  const all = [...L, 'arc k1 c d a', 'plane w 0', 'datum z 0', 'spot s 0', 'ref distance a b', 'ref pathlength l1 l2', 'dim arclength k1 #0', 'dim pathlength l1 l2 #1', 'collinear l1 z', 'symmetric a c w', 'online s w'];
  const model = readSketch3D(all, { dims: ['20 mm', '150 mm'], planes: ['roof.plane'], axes: ['mast.axis'], marks: ['peg.point'] });
  assert.deepEqual(writeSketch3D(model), all);
  assert.ok(!model.items.some(item => item.t === 'raw'));
  const solved = withAnswer3D(model, { points: {}, measured: [{ text: 'ref distance a b', value: 0.1 }] }), item = solved.items.find(row => row.driven);
  assert.equal(labelOfSize(solved, item), '(100 mm)');
  assert.equal(marks3D(solved).find(mark => mark.item === item).driven, true);
  const driving = editSize3D(solved, item, '90', []).model;
  assert.ok(writeSketch3D(driving).includes('dim distance a b #2'));
  assert.ok(writeSketch3D(editSize3D(driving, driving.items.find(row => row.value === '#2'), '', [], true).model).includes('ref distance a b'));
  const out = compact3D(model, writeItem3D);
  assert.deepEqual([out.planes, out.axes, out.marks], [['roof.plane'], ['mast.axis'], ['peg.point']]);
  const body = question3D(model, [], { path: 'A.mt', source: 'MT A {}' }).body;
  assert.deepEqual([body.planes, body.source], [['roof.plane'], 'MT A {}']);
});

test('the buttons for lengths, lines in line, mirror images and curves', () => {
  const model = readSketch3D([...L, 'point d 0mm 90mm 0mm', 'line l3 c d', 'arc k1 c d a', 'spline s1 a b d', 'edge rim 0 0', 'online a rim'], { references: ['p.solid'], picks: ['Pick(0 mm, 0 mm, 0 mm)'] });
  const curved = withAnswer3D(model, { points: {}, links: { rim: { is: 'curve', origin: [0, 0, 0], way: [1, 0, 0] } } });
  assert.ok(labels(offers3D(model, []).sizes).includes('Path length'));
  assert.deepEqual(labels(offers3D(model, ['k1']).sizes), ['Radius', 'Arc length']);
  assert.deepEqual(labels(offers3D(model, ['s1']).sizes), ['Length']);
  assert.ok(labels(offers3D(model, ['l1', 'X']).relations).includes('Collinear'));
  assert.ok(!labels(offers3D(model, ['l1', 'XY']).relations).includes('Collinear'));
  assert.deepEqual(offers3D(model, ['a', 'YZ', 'c']).relations.map(row => row.refs), [['a', 'c', 'YZ']]);
  assert.deepEqual(offers3D(model, ['a', 'c', 'l3']).relations.at(-1).refs, ['a', 'c', 'l3']);
  assert.deepEqual(offers3D(model, ['l1', 'l2', 'l3']).relations.find(row => row.word === 'symmetric').refs, ['l1', 'l2', 'l3']);
  assert.ok(labels(offers3D(model, ['c', 's1']).relations).includes('On s1'));
  assert.ok(!labels(offers3D(model, ['b', 's1']).relations).includes('On s1'));      // it goes through b
  assert.ok(labels(offers3D(curved, ['l1', 'rim']).relations).includes('Tangent'));
  assert.ok(!labels(offers3D(model, ['l1', 'rim']).relations).includes('Tangent'));      // both straight: collinear
});

const MODEL = `MT A { outputs { output Solid body source steps.base.solid; output Solid pipe source steps.tube.solid; }
  steps { module Geometry.Solids.Box base; module Geometry.Planes.OffsetPlane roof; module Geometry.Points.PointXYZ peg; module Geometry.Sketches.Sketch3D way; way.references = [base.solid];
  module Geometry.Solids.PipeAlongCurve tube; tube.path = way.path; module Geometry.Planes.PlaneAlongPath end; end.curve = way.path; } }`;

test('a part that cannot hold a point says why, and held points are told apart', () => {
  const wireframe = { meshes: [{ id: 'm1', output_port: 'body' }, { id: 'm2', output_port: 'pipe' }, { id: 'm3', label: 'loose' }] };
  assert.deepEqual(partUnder(wireframe, MODEL, 'way', { objectId: 'm1' }), { solid: 'base.solid' });
  assert.deepEqual(partUnder(wireframe, MODEL, 'way', { objectId: 'm2' }), { why: 'that part is made from this sketch' });
  assert.deepEqual(partUnder(wireframe, MODEL, 'way', { objectId: 'm3' }), { why: 'that part has no output in this file' });
  const model = readSketch3D(['corner a 0 0', ...L.slice(1), 'point d 0mm 0mm 1mm', 'point e 0mm 0mm 1mm', 'plane w 0', 'online c w', 'coincident d a'], { references: ['base.solid'], picks: ['Pick(0 mm, 0 mm, 0 mm)'], planes: ['roof.plane'] });
  assert.deepEqual([...heldTo3D(model)], [['a', 'base.solid'], ['c', 'roof.plane'], ['d', 'base.solid']]);
});

test('work planes and points of the model are listed, without what this sketch makes, and put in once', () => {
  assert.deepEqual(datums3D(MODEL, 'way').map(group => [group.label, group.rows.map(row => row.output)]), [['Planes', ['roof.plane']], ['Points', ['peg.point']]]);
  const [one, name] = addDatum3D(readSketch3D(L), 'plane', 'roof.plane', freshName3D), [two, again] = addDatum3D(one, 'plane', 'roof.plane', freshName3D);
  assert.deepEqual([name, again, two === one, writeSketch3D(one).at(-1)], ['roof', 'roof', true, 'plane roof 0']);
  assert.equal(writeSketch3D(addDatum3D(one, 'spot', 'peg.point', freshName3D)[0]).at(-1), 'spot peg 0');
});

test('a length only the kernel knows is asked for', async () => {
  const model = readSketch3D([...L, 'spline s1 a b c']), asked = [];
  const value = await measuredOnServer(model, { kind: 'pathlength', refs: ['s1'] }, [], {}, async body => { asked.push(body.entities.at(-1)); return { measured: [{ text: 'ref pathlength s1', value: 0.15 }] }; });
  assert.deepEqual([asked, value], [['ref pathlength s1'], 0.15]);
});
