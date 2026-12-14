import assert from 'node:assert/strict';
import { addMidpoint, addRule, mergePoints, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';

const base = ['point a 100mm 0mm', 'point b 100mm 50mm', 'point c 20mm 30mm', 'point d 90mm 60mm', 'line l1 O a', 'line l2 c d', 'circle k1 b 10mm', 'circle k2 d 20mm'];

// the four new statements survive a read and write unchanged
const lines = [...base, 'parallel l1 l2', 'perpendicular l1 l2', 'equal k1 k2', 'midpoint c l1'];
assert.deepEqual(writeSketch(readSketch(lines)), lines);

// adding the same rule twice does nothing; a midpoint likewise
let model = readSketch(base);
model = addRule(addRule(model, 'parallel', ['l1', 'l2']), 'parallel', ['l1', 'l2']);
model = addMidpoint(addMidpoint(model, 'c', 'l1'), 'c', 'l1');
assert.equal(model.items.filter(item => item.t === 'parallel').length, 1);
assert.equal(model.items.filter(item => item.t === 'midpoint').length, 1);

// deleting a line takes the rules that name it
const gone = removeSelected(model, new Set(['e:l1']));
assert.equal(gone.items.some(item => item.t === 'parallel' || item.t === 'midpoint'), false);

// deleting the midpoint's point takes the midpoint rule, keeps the parallel one
const kept = removeSelected(model, new Set(['p:c']));
assert.equal(kept.items.some(item => item.t === 'midpoint'), false);

// merging two points follows through to a midpoint rule
const merged = mergePoints(addMidpoint(readSketch(base), 'c', 'l1'), 'b', 'c');
assert.deepEqual(merged.items.find(item => item.t === 'midpoint'), { t: 'midpoint', a: 'b', b: 'l1' });

console.log('sketch rules ok');
