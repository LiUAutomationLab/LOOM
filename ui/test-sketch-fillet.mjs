import assert from 'node:assert/strict';
import { cornerEdges, cornerLines, filletCorner, filletPoint, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';

// The Fillet tool writes a `fillet` statement, the same one a sketch typed by hand uses: the solver works out the arc, where it touches the
// two edges and the edges cut back to it (mtstudio/kernel/sketch.py, tested in tests/test_sketch_language.py). The editor keeps the corner.

// an L: the corner at the origin, arms 100 mm long along +x and +y
const corner = readSketch(['point o 0 0', 'point a 0.1 0', 'point b 0 0.1', 'line la o a', 'line lb o b', 'horizontal la', 'vertical lb']);
assert.equal(cornerLines(corner, 'o').length, 2);

const rounded = filletCorner(corner, 'o', 0.01, '10 mm');
const fillet = rounded.items.find(i => i.t === 'fillet');
assert.ok(fillet, 'a fillet statement is added');
assert.deepEqual(writeSketch(rounded).slice(-1), ['fillet f1 la lb #0']);
assert.deepEqual(rounded.dims, ['10 mm'], 'the radius is a dimension, so it can follow a parameter');
assert.equal(filletPoint(rounded, fillet), 'o');
assert.ok(rounded.items.some(i => i.t === 'point' && i.name === 'o'), 'the corner stays (dimensions to it still hold)');
assert.ok(rounded.items.some(i => i.t === 'horizontal') && rounded.items.some(i => i.t === 'vertical'), 'the level and plumb rules stay');
assert.deepEqual(writeSketch(readSketch(writeSketch(rounded))), writeSketch(rounded), 'it reads back as it was written');
assert.equal(filletCorner(rounded, 'o', 0.005), null, 'a corner is rounded once');

// deleting one of the lines takes the fillet and its radius with it
const gone = removeSelected(rounded, new Set(['e:la']));
assert.equal(gone.items.some(i => i.t === 'fillet'), false);
assert.deepEqual(gone.dims, []);

// a radius too big for the arms, a straight line through the point, and a corner of three lines are refused
assert.equal(filletCorner(corner, 'o', 0.2), null);
assert.equal(filletCorner(readSketch(['point a -0.1 0', 'point o 0 0', 'point b 0.1 0', 'line l1 a o', 'line l2 o b']), 'o', 0.01), null);
assert.equal(filletCorner(readSketch(['point o 0 0', 'point a 0.1 0', 'point b 0 0.1', 'point c -0.1 0', 'line l1 o a', 'line l2 o b', 'line l3 o c']), 'o', 0.01), null);

// a line and an arc, and a chord with its arc (they meet at both ends: the statement names the corner point)
const knob = readSketch(['point a 0.02 0', 'point b -0.02 0', 'line chord b a', 'arc dome O a b']);
assert.equal(cornerEdges(knob, 'a').length, 2);
assert.deepEqual(writeSketch(filletCorner(knob, 'a', 0.004)).slice(-1), ['fillet f1 a #0']);
const joint = readSketch(['point p 0.03 0', 'point q 0.05 0.02', 'point c 0.03 0.02', 'line l1 O p', 'arc k c p q']);
assert.deepEqual(writeSketch(filletCorner(joint, 'p', 0.002)).slice(-1), ['fillet f1 l1 k #0']);
// construction edges are no corner
assert.equal(cornerEdges(readSketch(['point o 0 0', 'point a 0.1 0', 'point b 0 0.1', 'line la o a', 'line lb o b', 'construction lb']), 'o'), null);

console.log('sketch fillet: ok');
