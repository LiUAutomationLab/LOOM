import assert from 'node:assert/strict';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { resolve } from 'node:path';
import { addCentreRectangle, addEdge, addPlacedPoint, addPoint, addPolygon, addSlot, applySolved, edgesOf, readSketch, removeSelected, trimEdge, writeSketch } from './src/sketch/sketchModel.js';

// Pass 9: deleting a shape took only the shape, its end points stayed as loose points. They go with it unless something else uses them.
const names = model => model.items.filter(item => item.t === 'point').map(item => item.name).sort();

test('a deleted line takes its end points; a point shared with another line stays', () => {
  const m = readSketch(['point a 0 0', 'point b 10mm 0', 'point c 10mm 10mm', 'line l1 a b', 'line l2 b c'], []);
  const gone = removeSelected(m, new Set(['e:l1']));
  assert.deepEqual(names(gone), ['b', 'c'], 'a is gone, b still ends l2');
  assert.deepEqual(names(removeSelected(gone, new Set(['e:l2']))), []);
});

const left = (rows, keys, dims = [], angles = []) => writeSketch(removeSelected(readSketch(rows, dims, angles), new Set(keys)));
const LINE = ['point p1 0 0', 'point p2 10mm 0', 'line l1 p1 p2'];
const CROSS = ['point p3 0 -5mm', 'point p4 0 5mm', 'line l2 p3 p4'];
const CROSS_OUT = ['point p3 0mm -5mm', 'point p4 0mm 5mm', 'line l2 p3 p4'];

test('a spline takes its points; a circle, an arc and an ellipse take their centres', () => {
  const m = readSketch(['point p 5mm 5mm', 'circle c1 p 3mm', 'point s1 0 0', 'point s2 10mm 5mm', 'point s3 20mm 0', 'spline sp s1 s2 s3'], []);
  assert.deepEqual(names(removeSelected(m, new Set(['e:c1']))), ['s1', 's2', 's3']);
  assert.deepEqual(names(removeSelected(m, new Set(['e:sp']))), ['p']);
  assert.deepEqual(left(['point p1 0 0', 'point p2 5mm 0', 'point p3 0 5mm', 'arc k1 p1 p2 p3'], ['e:k1']), []);
  assert.deepEqual(left(['point p1 0 0', 'ellipse e1 p1 5mm 3mm'], ['e:e1']), []);
  assert.deepEqual(names(removeSelected(readSketch(['point p1 0 0', 'circle c1 p1 3mm', 'circle c2 p1 5mm'], []), new Set(['e:c1']))), ['p1'], 'the other circle has the same centre');
});

// 2026-12-24 (Oscar): "deleting a line leaves its end points behind": any size or relation left on an end kept it.
test('the sizes and relations of a deleted line do not keep its end points', () => {
  assert.deepEqual(left([...LINE, 'horizontal l1', 'dim distance p1 p2 #0'], ['e:l1'], ['10 mm']), [], 'its length');
  assert.deepEqual(left([...LINE, 'dim dx p1 p2 #0', 'dim dy O p1 #1'], ['e:l1'], ['10 mm', '0 mm']), [], 'its width, and its place from the origin');
  for (const rule of ['coincident p1 O', 'horizontal p1 O', 'fix p1', 'midpoint O p1 p2']) assert.deepEqual(left([...LINE, rule], ['e:l1']), [], rule);
  for (const rule of ['online p1 l2', 'midpoint p1 l2', 'along p1 l2 0.3', 'dim gap p1 l2 #0']) assert.deepEqual(left([...CROSS, ...LINE, rule], ['e:l1'], ['3 mm']), CROSS_OUT, rule);
  assert.deepEqual(left(['point p1 0 0', 'circle c1 p1 3mm', 'dim diameter c1 #0', 'dim dx O p1 #1'], ['e:c1'], ['6 mm', '2 mm']), [], 'a sized and placed circle');
});

test('the sizes that go give up their entries, and the others keep theirs', () => {
  const m = readSketch([...LINE, ...CROSS, 'dim distance p1 p2 #0', 'dim distance p3 p4 #1'], ['10 mm', '7 mm']), gone = removeSelected(m, new Set(['e:l1']));
  assert.deepEqual(writeSketch(gone), [...CROSS_OUT, 'dim distance p3 p4 #0']);
  assert.deepEqual(gone.dims, ['7 mm']);
});

test('a closed rectangle of four lines: one side goes, all four corners stay with their sizes; then the rest goes', () => {
  const rows = ['point p1 0 0', 'point p2 10mm 0', 'point p3 10mm 5mm', 'point p4 0 5mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1', 'dim dx p1 p2 #0', 'dim dy p2 p3 #1'];
  const open = removeSelected(readSketch(rows, ['10 mm', '5 mm']), new Set(['e:l1']));
  assert.deepEqual(names(open), ['p1', 'p2', 'p3', 'p4']);
  assert.deepEqual(open.dims, ['10 mm', '5 mm'], 'the width still holds the two sides apart');
  assert.deepEqual(names(removeSelected(open, new Set(['e:l2']))), ['p1', 'p3', 'p4']);
  assert.deepEqual(left(rows, ['e:l1', 'e:l2', 'e:l3', 'e:l4'], ['10 mm', '5 mm']), [], 'several at once');
});

test('a size to another curve goes with the line, and that curve keeps its points and its own sizes', () => {
  assert.deepEqual(left([...CROSS, ...LINE, 'dim distance p3 p4 #0', 'dim distance p1 p3 #1'], ['e:l1'], ['10 mm', '5 mm']), [...CROSS_OUT, 'dim distance p3 p4 #0']);
});

// Shapes kept as one statement have sides only once the solver has answered, so these run with the real one.
const root = resolve('..');
const PYTHON = [process.env.MT_PYTHON, process.env.PYTHON_PATH, resolve(root, '.venv/Scripts/python.exe'), resolve(root, '.venv/bin/python')].find(path => path && existsSync(path));
const solver = { skip: PYTHON ? false : 'no Python environment beside this checkout' };
const PROGRAM = `import sys, json
from mtstudio.kernel.sketch import editor_state
print(json.dumps([editor_state(row, [0.003]) for row in json.load(sys.stdin)]))`;
function solved(sketches) {
  const out = spawnSync(PYTHON, ['-c', PROGRAM], { input: JSON.stringify(sketches), env: { ...process.env, PYTHONPATH: root }, encoding: 'utf8', timeout: 120000 });
  assert.equal(out.status, 0, out.stderr);
  return JSON.parse(out.stdout.trim().split('\n').pop()).map((answer, i) => applySolved(readSketch(sketches[i], ['3 mm']), answer.points, answer.radii, answer.ellipses, answer));
}
const edgeKeys = model => new Set(edgesOf(model).map(edge => `e:${edge.name}`));

test('a rectangle, slot, polygon or text deleted whole takes the points it was drawn from', solver, () => {
  const shapes = [['point p1 0 0', 'point p2 5mm 4mm', 'rectangle r1 p1 p2'], ['point p1 0 0', 'rectangle r1 centre p1 9mm 5mm'], ['point p1 0 0', 'point p2 15mm 0', 'slot s1 p1 p2 4mm'], ['point p1 0 0', 'polygon G1 p1 6 8mm'],
    ['point p1 0 0', 'point p2 5mm 4mm', 'rectangle r1 p1 p2', 'dim dx O p1 #0']];
  for (const [i, model] of solved(shapes).entries()) {
    assert.ok(edgesOf(model).length >= 4, 'the solver made its sides');
    assert.deepEqual(writeSketch(removeSelected(model, edgeKeys(model))), [], shapes[i].at(-1));
  }
  assert.deepEqual(left(['point p1 0 0', 'text t1 p1 5mm "p1 p1"'], ['e:t1']), []);
});

test('one side of a rectangle goes, then the rest: nothing is left', solver, () => {
  const [model] = solved([['point p1 0 0', 'point p2 5mm 4mm', 'rectangle r1 p1 p2']]), open = removeSelected(model, new Set(['e:r1.s1']));
  assert.equal(edgesOf(open).length, 3);
  assert.deepEqual(names(open), ['p1', 'p2', 'r1.p1', 'r1.p2', 'r1.p3', 'r1.p4'], 'the corners still end the three sides, and the two it was drawn from hold two of them');
  assert.deepEqual(writeSketch(removeSelected(open, edgeKeys(open))), []);
});

test('a centre rectangle takes its centre and the two points that hold it there', () => {
  const keys = list => new Set(list.map(name => `e:${name}`)), m = addCentreRectangle(readSketch([], []), [0.02, 0.01], [0.01, 0.005]);
  assert.equal(names(m).length, 7);
  const noBottom = removeSelected(m, keys(['l1']));
  assert.equal(names(noBottom).length, 6, 'the middle of the bottom goes with it; the centre is still level with the left side');
  assert.deepEqual(writeSketch(removeSelected(noBottom, keys(['l2', 'l3', 'l4']))), []);
  assert.deepEqual(writeSketch(removeSelected(m, keys(['l1', 'l2', 'l3', 'l4']))), []);
  assert.deepEqual(names(removeSelected(addCentreRectangle(readSketch(['point placed1 0 0']), [0, 0], [0.01, 0.005], 'placed1'), keys(['l1', 'l2', 'l3', 'l4']))), ['placed1']);
});

test('a polygon and a slot of the tools, all their shapes deleted, leave nothing', () => {
  for (const m of [addPolygon(readSketch([], []), [0, 0], [0.01, 0], 6), addSlot(readSketch([], []), [0, 0], [0.02, 0], 0.004)]) assert.deepEqual(writeSketch(removeSelected(m, edgeKeys(m))), []);
});

test('a point placed with the Point tool stays, also as the end or centre of what is deleted or trimmed', () => {
  let [m, spot] = addPlacedPoint(readSketch([], []), 0, 0), end, line, ring;
  assert.match(writeSketch(m)[0], /^point placed1 /, 'the name says it was placed on purpose, so a saved sketch still knows');
  [m, end] = addPoint(m, 0.01, 0); [m, line] = addEdge(m, 'line', { a: spot, b: end }); [m, ring] = addEdge(m, 'circle', { c: spot, r: 0.003 });
  assert.deepEqual(names(removeSelected(m, new Set([`e:${line}`, `e:${ring}`]))), ['placed1']);
  assert.deepEqual(names(removeSelected(m, new Set([`e:${line}`, `e:${ring}`, 'p:placed1']))), [], 'picked itself, it goes');
  const cut = trimEdge(readSketch(['point placed1 0 0', 'point p2 10mm 0', 'line l1 placed1 p2', 'point p3 5mm -5mm', 'point p4 5mm 5mm', 'line l2 p3 p4'], []), 'l1', 0.002, 0);
  assert.ok(names(cut).includes('placed1'), 'trimmed away from it');
});

test('a point drawn on its own is never touched, nor its sizes to what is left', () => {
  assert.deepEqual(left([...CROSS, ...LINE, 'point p9 3mm 3mm', 'dim distance p9 p3 #0', 'dim distance p9 p1 #1'], ['e:l1'], ['8 mm', '4 mm']), [...CROSS_OUT, 'point p9 3mm 3mm', 'dim distance p9 p3 #0']);
});

test('a line trimmed away whole takes its ends, sizes or not', () => {
  const m = readSketch([...LINE, 'dim distance p1 p2 #0'], ['10 mm']);
  assert.deepEqual(writeSketch(trimEdge(m, 'l1', 0.005, 0)), []);
  assert.deepEqual(writeSketch(trimEdge(readSketch(['point p1 0 0', 'circle c1 p1 3mm', 'dim dx O p1 #0'], ['2 mm']), 'c1', 0.003, 0)), []);
});

// Whatever is deleted, no statement left may name something that is gone.
test('no statement is left naming a shape or point that is gone', () => {
  const rows = ['point p1 0 0', 'point p2 10mm 0', 'point p3 10mm 5mm', 'point p4 0 5mm', 'line l1 p1 p2', 'line l2 p2 p3', 'line l3 p3 p4', 'line l4 p4 p1', 'point p5 5mm 2mm', 'circle c1 p5 1mm', 'point p6 7mm 2mm', 'circle c2 p6 1mm',
    'point p7 5mm 0', 'point p8 5mm 5mm', 'axis ax1 p7 p8', 'fillet f1 l1 l2 1mm', 'fillet f2 p4 1mm', 'symmetric l2 l4 ax1', 'symmetric p1 p2 ax1', 'symmetric c1 c2 ax1', 'equal c1 c2', 'tangent c1 l1 p7', 'concentric c1 c2', 'online p7 l1', 'midpoint p8 l3', 'offset o1 1mm l1 l2',
    'parallel l1 l3', 'dim gap p5 l1 #0', 'dim radius c1 #1', 'dim offset c1 c2 #2', 'dim distance p5 p6 #3 condition min c1 min c2', 'dim pathlength l1 l2 #4', 'ref distance p1 p3', 'construction l4 ax1'];
  const dims = ['2 mm', '1 mm', '0 mm', '2 mm', '15 mm'], all = readSketch(rows, dims), known = new Set(all.items.map(item => item.name || (item.t === 'raw' && item.text.split(/\s+/)[1])).filter(name => /^[a-z]+\d+$/.test(name || '')));
  for (const a of ['p1', 'p5', 'p7', 'l1', 'l2', 'l3', 'l4', 'c1', 'c2', 'ax1', 'f1', 'f2']) for (const b of ['l1', 'l2', 'c1', 'ax1', 'p4']) {
    const key = name => `${name[0] === 'p' ? 'p' : 'e'}:${name}`, out = writeSketch(removeSelected(all, new Set([key(a), key(b)])));
    const has = new Set(out.filter(row => /^(point|line|axis|circle|fillet|offset) /.test(row)).map(row => row.split(/\s+/)[1]));
    for (const row of out) for (const word of row.split(/\s+/).slice(1)) if (known.has(word)) assert.ok(has.has(word), `deleting ${a} and ${b} left "${row}", and ${word} is gone`);
  }
});
