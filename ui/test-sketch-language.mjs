import assert from 'node:assert/strict';
import { isConstruction, lengthOf, mergePoints, readSketch, removeSelected, rulesOf, setConstruction, setSize, writeSketch } from './src/sketch/sketchModel.js';

// The statements added to the sketch language read into the editor's own items and are written back as they were; shorthands are kept as typed.
const rows = [
  'point a 47.5mm 20mm', 'point b 0.1 0', 'point c 1in 0', 'line l1 O a', 'line l2 a b', 'circle k b 6mm', 'arc q c a b',
  'tangent l2 k', 'construction k', 'midpoint c O b', 'midpoint a l1', 'fillet f1 l1 l2 #0', 'fillet f2 b #1',
  'dim diameter k #2', 'dim corner l1 l2 65', 'dim corner l1 l2 @0',
  'rectangle r O 40mm 30mm', 'slot s a b 6mm', 'polygon h O 6 10mm flats', 'ellipse e O 5mm 3mm 30',
];
const model = readSketch(rows, ['2 mm', '3 mm', '12 mm'], ['30 deg']);
assert.equal(model.items.filter(item => item.t === 'raw').length, 3, 'only the shorthands are kept as typed');
const point = name => model.items.find(item => item.t === 'point' && item.name === name);
assert.equal(point('a').u, 0.0475);
assert.equal(point('c').u, 0.0254);
assert.equal(model.items.find(item => item.t === 'circle').r, 0.006);
const written = writeSketch(model);
assert.deepEqual(written.slice(3), rows.slice(3).map(row => row), 'lengths typed in millimetres come back as typed');
assert.equal(written[0], 'point a 47.5mm 20mm', 'lengths are written back in millimetres with the unit (the same point)');
assert.deepEqual(writeSketch(readSketch(written)), written);

assert.equal(lengthOf('2ft'), 0.6096);
assert.ok(Number.isNaN(lengthOf('3furlong')));

// construction on and off
assert.ok(isConstruction(model, 'k'));
const off = setConstruction(model, 'k', false);
assert.equal(isConstruction(off, 'k'), false);
assert.equal(off.items.some(item => item.t === 'construction'), false, 'an empty construction statement goes');
assert.ok(isConstruction(setConstruction(off, 'l1', true), 'l1'));

// deleting a point or an edge takes the new rules that name it
const noB = removeSelected(model, new Set(['p:b']));
const left = writeSketch(noB);
assert.ok(!left.some(row => row.startsWith('midpoint c O b') || row.startsWith('fillet f2') || row.startsWith('tangent') || row.startsWith('dim diameter')), left.join('\n'));
assert.ok(left.includes('fillet f1 l1 #0') === false && !left.some(row => row.startsWith('fillet f1')), 'l2 went with b, so fillet f1 goes');
assert.ok(left.includes('dim corner l1 l2 65') === false, 'the corner angle on l2 goes');
assert.deepEqual(noB.dims, [], 'no dimension is left that nothing uses');
assert.deepEqual(noB.angles, []);

// merging points keeps a two-point midpoint pointing at the right names
const merged = writeSketch(mergePoints(readSketch(['point a 0.1 0', 'point b 0.2 0', 'point m 0.15 0', 'point n 0.3 0', 'midpoint m a n']), 'b', 'n'));
assert.ok(merged.includes('midpoint m a b'));

// a circle with a diameter dimension given a radius in the panel: the dimension becomes a radius (not a second, clashing one)
const sized = setSize(readSketch(['point c 0 0', 'circle k c 0.01', 'dim diameter k #0'], ['20 mm']), { t: 'circle', name: 'k', c: 'c', r: 0.01 }, '15 mm');
assert.deepEqual(writeSketch(sized), ['point c 0mm 0mm', 'circle k c 10mm', 'dim radius k #0']);
assert.deepEqual(sized.dims, ['15 mm']);

assert.ok(rulesOf(model, 'e', 'l2').some(row => row.label === 'fillet f1'));
assert.ok(rulesOf(model, 'p', 'b').some(row => row.label === 'fillet f2'));
console.log('sketch language: ok');
