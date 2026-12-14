import assert from 'node:assert/strict';
import { setSize, addDimension, addDriven, anglePointsDimension, arcAngleDimension, arcGeometry, lineGap, mergePoints, pointLine, pointsAngle, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';

// The dimensions beyond length, radius and the two-line angle: read, written back, measured, and kept tidy when shapes are removed or merged.
const rows = [
  'point c 0mm 0mm fixed', 'point a 50mm 0mm', 'point b 0mm 50mm', 'point p 20mm 80mm', 'point d 0mm 100mm', 'point e 100mm 100mm',
  'line l1 c a', 'line l2 d e', 'arc k c a b', 'line s1 c b',
  'dim anglepts a c b 90', 'dim gap p l1 #0', 'dim between l1 l2 #1', 'dim arclength k #2', 'dim arcangle k @0',
];
const model = readSketch(rows, ['30 mm', '100 mm', '78 mm'], ['90 deg']);
assert.equal(model.items.filter(item => item.t === 'raw').length, 0, 'every new statement reads into an item');
assert.deepEqual(writeSketch(model), rows, 'and is written back as it was');
const dim = kind => model.items.find(item => item.t === 'dim' && item.kind === kind);
assert.deepEqual([dim('anglepts').a, dim('anglepts').b, dim('anglepts').c], ['a', 'c', 'b']);
assert.deepEqual([dim('gap').a, dim('gap').b], ['p', 'l1']);
assert.equal(dim('arclength').edge, 'k');

// measuring
assert.ok(Math.abs(pointsAngle(model, 'a', 'c', 'b') - 90) < 1e-9);
assert.ok(Math.abs(pointLine(model, 'p', 'l1').distance - 0.08) < 1e-9, 'a point to a line, square to it');
assert.deepEqual(pointLine(model, 'p', 'l1').foot.map(value => Number(value.toFixed(9))), [0.02, 0]);
assert.ok(Math.abs(lineGap(model, 'l1', 'l2').distance - 0.1) < 1e-9, 'the gap between two parallel lines');
const arc = arcGeometry(model, 'k');
assert.ok(Math.abs(arc.sweep - Math.PI / 2) < 1e-9 && Math.abs(arc.length - 0.05 * Math.PI / 2) < 1e-9 && Math.abs(arc.r - 0.05) < 1e-12);
assert.ok(Math.abs(arc.mid[0] - 0.05 * Math.SQRT1_2) < 1e-9 && Math.abs(arc.mid[1] - 0.05 * Math.SQRT1_2) < 1e-9);
assert.ok(Math.abs(arcGeometry({ ...model, items: model.items.map(item => item.name === 'k' ? { ...item, cw: true } : item) }, 'k').sweep - 3 * Math.PI / 2) < 1e-9, 'clockwise sweeps the long way round');

// adding and editing: a plain number is degrees, anything else goes in the angles list, and a second go edits the one that is there
let next = anglePointsDimension(model, 'a', 'c', 'b', '60');
assert.equal(next.items.filter(item => item.kind === 'anglepts').length, 1);
assert.equal(next.items.find(item => item.kind === 'anglepts').value, '60');
next = anglePointsDimension(model, 'a', 'c', 'b', 'tilt = 45 deg');
assert.equal(next.items.filter(item => item.kind === 'anglepts').length, 1, 'the same corner in the same order is the same dimension');
assert.ok(next.angles.includes('tilt = 45 deg'));
assert.equal(anglePointsDimension(model, 'b', 'c', 'a', '300').items.filter(item => item.kind === 'anglepts').length, 2, 'named the other way round it measures the other way: a different dimension');
assert.ok(Math.abs(pointsAngle(model, 'b', 'c', 'a') - 270) < 1e-9, 'counter-clockwise from b round to a is the long way');
next = arcAngleDimension(readSketch(['point c 0mm 0mm', 'point a 1000mm 0mm', 'point b 0mm 1000mm', 'arc k c a b'], [], []), 'k', '120');
assert.deepEqual(writeSketch(next).slice(-1), ['dim arcangle k 120']);
next = addDimension(readSketch(['point a 0mm 0mm', 'point b 1000mm 1000mm', 'point p 0mm 1000mm', 'line l a b'], [], []), { kind: 'gap', a: 'p', b: 'l' }, '5 mm');
assert.deepEqual(writeSketch(next).slice(-1), ['dim gap p l #0']);

// tidy when shapes go away
let gone = removeSelected(model, new Set(['p:p']));
assert.ok(!gone.items.some(item => item.kind === 'gap'), 'a gap goes with its point');
assert.equal(gone.dims.length, 2, 'and its value leaves the list');
gone = removeSelected(model, new Set(['e:l1']));
assert.ok(!gone.items.some(item => item.kind === 'gap' || item.kind === 'between'), 'and with its line');
gone = removeSelected(model, new Set(['p:b']));
assert.ok(!gone.items.some(item => item.kind === 'anglepts'), 'an angle at three points goes with any of them');
gone = removeSelected(model, new Set(['e:k']));
assert.ok(!gone.items.some(item => item.kind === 'arclength' || item.kind === 'arcangle') && gone.angles.length === 0, 'arc dimensions go with the arc, and the angle entry too');
const merged = mergePoints(model, 'a', 'p');
assert.equal(merged.items.find(item => item.kind === 'gap').a, 'a', 'merging points moves a gap to the point that stays');
assert.ok(!mergePoints(model, 'a', 'c').items.some(item => item.kind === 'anglepts'), 'two of the three points becoming one removes the angle');
// driven (reference) dimensions: `ref ...` reads as a dimension with no value, is kept apart from the real ones, and writes back as it came
const driven = ['point a 0mm 0mm fixed', 'point b 60mm 80mm', 'point c 100mm 0mm', 'line l a b', 'line m a c', 'dim distance a b #0', 'ref distance b c', 'ref angle m l', 'ref corner l m', 'ref anglepts c a b', 'ref gap b m', 'ref between l m', 'ref diameter k', 'ref arclength k', 'ref arcangle k', 'ref radius k', 'ref dx a b'];
const refModel = readSketch(driven, ['100 mm'], []);
assert.equal(refModel.items.filter(item => item.t === 'raw').length, 0, 'every ref statement reads into an item');
assert.equal(refModel.items.filter(item => item.driven).length, 11);
assert.ok(refModel.items.filter(item => item.driven).every(item => item.value === undefined));
assert.deepEqual(writeSketch(refModel), driven, 'and writes back as it was, with no value');
assert.equal(refModel.items.filter(item => item.driven && item.kind === 'distance').length, 1);
assert.equal(readSketch(['ref'], [], []).items[0].t, 'raw', 'a bare ref is kept as typed');
const once = addDriven(refModel, { kind: 'distance', a: 'b', b: 'c' });
assert.equal(once.items.length, refModel.items.length, 'the same reference twice is one');
assert.equal(addDriven(refModel, { kind: 'distance', a: 'a', b: 'c' }).items.length, refModel.items.length + 1);
// they do not stand in for a real dimension: setting the length of a line edits the real one only
assert.equal(setSize(readSketch(['point a 0mm 0mm', 'point b 1000mm 0mm', 'line l a b', 'ref distance a b'], [], []), { t: 'line', name: 'l', a: 'a', b: 'b' }, '5 mm').items.filter(item => item.t === 'dim' && !item.driven).length, 1);
assert.ok(!removeSelected(refModel, new Set(['p:c'])).items.some(item => item.driven && item.kind === 'distance'), 'a reference goes with the point it measures');
console.log('sketch dimension tests passed');
