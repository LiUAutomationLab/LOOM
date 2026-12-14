import assert from 'node:assert/strict';
import { equalAll, pairDimension, readSketch, ruleEach, writeSketch } from './src/sketch/sketchModel.js';

const model = readSketch(['point a 0 0', 'point b 0.04 0.03', 'point c 0.1 0.1', 'line l1 a b', 'line l2 b c', 'line l3 c a']);

// across, up and distance between two points: added, then edited, and written so that the value is positive
let m = pairDimension(model, 'a', 'b', 'dx', '40 mm');
assert.ok(writeSketch(m).includes('dim dx a b #0'));
m = pairDimension(m, 'a', 'b', 'dx', 'reach = 45 mm');
assert.equal(m.items.filter(i => i.t === 'dim').length, 1);
assert.equal(m.dims[0], 'reach = 45 mm');
m = pairDimension(m, 'b', 'a', 'dy', '30 mm');                    // b to a would be negative: written a to b
assert.ok(writeSketch(m).includes('dim dy a b #1'));
m = pairDimension(m, 'b', 'a', 'distance', '50 mm');
assert.ok(writeSketch(m).includes('dim distance b a #2'));
assert.equal(pairDimension(m, 'a', 'b', 'distance', '60 mm').dims[2], '60 mm', 'distance is the same either way round');

// one rule on each of several lines, and equal as a chain from the first
assert.equal(ruleEach(model, 'horizontal', ['l1', 'l3']).items.filter(i => i.t === 'horizontal').length, 2);
assert.equal(ruleEach(ruleEach(model, 'horizontal', ['l1']), 'horizontal', ['l1']).items.filter(i => i.t === 'horizontal').length, 1);
const eq = equalAll(model, ['l1', 'l2', 'l3']);
assert.deepEqual(eq.items.filter(i => i.t === 'equal').map(i => i.refs.join()), ['l1,l2', 'l1,l3']);
assert.deepEqual(writeSketch(readSketch(writeSketch(eq))), writeSketch(eq));

console.log('sketch multi ok');
