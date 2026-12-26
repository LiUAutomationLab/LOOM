import test from 'node:test';
import assert from 'node:assert/strict';
import { addDimension, addEdge, applySolved, addPoint, addRectangle, addRule, arcThrough, dimensionLabel, dimensionText, edgesOf, emptySketch, evalDimension, listItems, mergePoints, pointsOf, readSketch, removeSelected, stringsIn, writeSketch } from './src/sketch/sketchModel.js';

const RECT = ['point a 100mm 0mm', 'point b 100mm 50mm', 'line l1 O a', 'line l2 a b', 'horizontal l1', 'vertical l2', 'dim dx O a #0', 'arc k O a b cw', 'circle c1 b 10mm', 'spline s a b O', 'axis ax O b', 'dim radius c1 #1'];

test('statements survive a read and a write', () => {
  assert.deepEqual(writeSketch(readSketch(RECT, ['inputs.w', '10 mm'])), RECT);
});

test('a sketch in bare metres is read as before and written back in millimetres', () => {
  assert.deepEqual(writeSketch(readSketch(['point a 0.1 0', 'circle c a 0.0125'])), ['point a 100mm 0mm', 'circle c a 12.5mm']);
});

test('a rectangle is four points, four lines and four rules', () => {
  const model = addRectangle(emptySketch(), [0, 0], [0.1, 0.05]);
  assert.equal(pointsOf(model).length, 4);
  assert.equal(edgesOf(model).length, 4);
  assert.equal(model.items.filter(item => item.t === 'horizontal').length, 2);
  assert.equal(model.items.filter(item => item.t === 'vertical').length, 2);
});

test('a rule is added once', () => {
  let model = emptySketch();
  model = addRule(model, 'horizontal', ['l1']);
  model = addRule(model, 'horizontal', ['l1']);
  assert.equal(model.items.length, 1);
});

test('merging two points moves references and drops an edge that collapses', () => {
  let m = emptySketch(), a, b, c, line;
  [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 1, 0); [m, c] = addPoint(m, 2, 0);
  [m, line] = addEdge(m, 'line', { a, b });
  [m] = addEdge(m, 'line', { a: b, b: c });
  const merged = mergePoints(m, a, b);
  assert.equal(pointsOf(merged).length, 2);
  assert.deepEqual(edgesOf(merged).map(edge => [edge.a, edge.b]), [[a, c]]);
  assert.ok(!edgesOf(merged).some(edge => edge.name === line));
});

test('merging into the origin keeps the origin', () => {
  let m = emptySketch(), a;
  [m, a] = addPoint(m, 0, 0);
  [m] = addEdge(m, 'axis', { a, b: 'O' });
  const merged = mergePoints(m, a, 'O');
  assert.equal(pointsOf(merged).length, 0);
});

test('deleting a point takes its edges and rules, and dimension numbers close up', () => {
  let model = readSketch(['point a 1 0', 'point b 1 1', 'line l1 O a', 'line l2 a b', 'horizontal l1', 'dim dx O a #0', 'dim dy a b #1', 'dim distance O b #2'], ['1 mm', '2 mm', '3 mm']);
  model = removeSelected(model, new Set(['p:a']));
  assert.deepEqual(writeSketch(model), []);      // b ended l2 alone: its size does not keep it (2026-12-24)
  model = removeSelected(readSketch(['point a 1 0', 'point b 1 1', 'line l1 O a', 'line l2 a b', 'line l3 b O', 'dim dx O a #0', 'dim dy a b #1', 'dim distance O b #2'], ['1 mm', '2 mm', '3 mm']), new Set(['p:a']));
  assert.deepEqual(writeSketch(model), ['point b 1000mm 1000mm', 'line l3 b O', 'dim distance O b #0']);
  assert.deepEqual(model.dims, ['3 mm']);
});

test('adding a dimension allocates the next number', () => {
  let m = emptySketch();
  m = addDimension(m, { kind: 'dx', a: 'O', b: 'p' }, '5 mm');
  m = addDimension(m, { kind: 'radius', edge: 'c' }, 'inputs.r');
  assert.deepEqual(writeSketch(m), ['dim dx O p #0', 'dim radius c #1']);
});

test('dimension expressions evaluate to metres', () => {
  const parameters = [{ name: 'height', default: '0.2 m' }];
  const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-12, `${a} vs ${b}`);
  near(evalDimension('45 mm'), 0.045);
  near(evalDimension('45'), 0.045);
  near(evalDimension('1 in'), 0.0254);
  near(evalDimension('inputs.height', parameters), 0.2);
  near(evalDimension('inputs.height / 2 + 5 mm', parameters), 0.105);
  near(evalDimension('2 * inputs.height', parameters), 0.4);
  near(evalDimension('(10 mm + 5 mm) * 2'), 0.03);
  near(evalDimension('width = 120 mm'), 0.12);
  assert.ok(Number.isNaN(evalDimension('inputs.missing', parameters)));
  assert.ok(Number.isNaN(evalDimension('banana')));
});

test('a bare number is written with its millimetres, and labels name their parameter', () => {
  assert.equal(dimensionText(' 45 '), '45 mm');
  assert.equal(dimensionText('inputs.h'), 'inputs.h');
  assert.equal(dimensionLabel('45 mm'), '45 mm');
  assert.equal(dimensionLabel('inputs.h', [{ name: 'h', default: '10 mm' }]), 'h = 10 mm');
  assert.equal(dimensionLabel('w = 20 mm'), 'w = 20 mm');
});

test('a three-point arc finds its centre and direction', () => {
  const ccw = arcThrough([1, 0], [0, 1], [Math.SQRT1_2, Math.SQRT1_2]);
  assert.ok(Math.hypot(...ccw.center) < 1e-9);
  assert.equal(ccw.cw, false);
  const cw = arcThrough([0, 1], [1, 0], [Math.SQRT1_2, Math.SQRT1_2]);
  assert.equal(cw.cw, true);
  assert.equal(arcThrough([0, 0], [1, 0], [2, 0]), null);
});

test('module bindings read back', () => {
  assert.deepEqual(stringsIn('[\n  "point a 0 0",\n  "line l O a"\n]'), ['point a 0 0', 'line l O a']);
  assert.deepEqual(listItems('[0.1 m, inputs.h, max(1 m, 2 m)]'), ['0.1 m', 'inputs.h', 'max(1 m, 2 m)']);
  assert.deepEqual(listItems(undefined), []);
});

test('a rectangle corner that snapped to the origin is attached to it', () => {
  const model = addRectangle(emptySketch(), [0, 0], [0.1, 0.06], ['O', undefined]);
  assert.equal(pointsOf(model).length, 3);   // the origin is built in, so only three new points
  assert.ok(writeSketch(model).some(row => /^line \S+ O \S+$/.test(row)));
});

test('an ellipse keeps the sizes its dimensions give (applySolved), so its statement, snaps and panel follow an edited dim major', () => {
  const model = readSketch(['point c 0mm 0mm', 'ellipse e c 20mm 8mm', 'dim major e #0', 'dim minor e #1'], ['28 mm', '8 mm']);
  const solved = applySolved(model, { c: [0, 0] }, {}, { e: [0.028, 0.008] });
  const e = edgesOf(solved).find(edge => edge.name === 'e');
  assert.equal(e.rx, 0.028); assert.equal(e.ry, 0.008);
  assert.ok(writeSketch(solved).includes('ellipse e c 28mm 8mm'), writeSketch(solved).join(' | '));
  assert.equal(applySolved(model, { c: [0, 0] }, {}).items.find(item => item.name === 'e').rx, 0.02, 'no sizes from the solver: as it was');
});
