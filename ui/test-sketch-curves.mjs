import assert from 'node:assert/strict';
import { arcShape, carrierCrossings, param, pointAtParam, TAU } from './src/sketch/sketchIntersect.js';
import { extendEdge, readSketch, trimEdge, writeSketch } from './src/sketch/sketchModel.js';

const near = (a, b, places = 6) => Math.abs(a - b) < 10 ** -places;
const point = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [p.u, p.v]; };
const of = (model, t) => model.items.filter(i => i.t === t);

// ---- the geometry
const unit = { k: 'circle', c: [0, 0], r: 1 };
const across = { k: 'line', a: [-2, 0.5], b: [2, 0.5] };
const hits = carrierCrossings(unit, across).map(p => p.map(x => Math.round(x * 1e6) / 1e6)).sort((x, y) => x[0] - y[0]);
assert.deepEqual(hits, [[-0.866025, 0.5], [0.866025, 0.5]], 'a line through a circle');
assert.equal(carrierCrossings(unit, { k: 'line', a: [-2, 1.5], b: [2, 1.5] }).length, 0, 'a line that misses');
assert.equal(carrierCrossings(unit, { k: 'line', a: [-0.5, 0.5], b: [0.5, 0.5] }).length, 0, 'a segment that does not reach the circle');
assert.equal(carrierCrossings(unit, { k: 'circle', c: [1, 0], r: 1 }).length, 2, 'two circles');
assert.equal(carrierCrossings(unit, { k: 'circle', c: [3, 0], r: 1 }).length, 0, 'two circles apart');
// an arc counts only where it exists: the upper-right quarter of the unit circle against the line y = 0.5 meets it once
const quarter = arcShape([0, 0], [1, 0], [0, 1], false);
assert.ok(near(quarter.sweep, Math.PI / 2));
assert.deepEqual(carrierCrossings(across, quarter).map(p => p.map(x => Math.round(x * 1e6) / 1e6)), [[0.866025, 0.5]]);
// a clockwise arc from the top round to the right is the same quarter, the other way
const turnedBack = arcShape([0, 0], [0, 1], [1, 0], true);
assert.ok(near(turnedBack.sweep, Math.PI / 2));
assert.ok(near(param(turnedBack, [Math.SQRT1_2, Math.SQRT1_2]), Math.PI / 4));
assert.ok(near(pointAtParam(turnedBack, Math.PI / 2)[0], 1) && near(pointAtParam(turnedBack, Math.PI / 2)[1], 0));

// ---- trim a line at a circle
const lineAndCircle = readSketch(['point a -0.1 0.02', 'point b 0.1 0.02', 'line h a b', 'point c 0 0', 'circle k c 0.05']);
const cut = trimEdge(lineAndCircle, 'h', 0.09, 0.02);                  // click the part outside the circle on the right
const rest = of(cut, 'line')[0];
assert.ok(near(point(cut, rest.b)[0], 0.0458258, 5) || near(point(cut, rest.a)[0], 0.0458258, 5), 'the line now ends where the circle is');
assert.ok(cut.items.some(i => i.t === 'online' && i.b === 'k'), 'held on the circle');
// click inside the circle: the middle goes, two pieces stay
const middle = trimEdge(lineAndCircle, 'h', 0.0, 0.02);
assert.equal(of(middle, 'line').length, 2);

// ---- trim a circle: it becomes an arc
const crossed = readSketch(['point c 0 0', 'circle k c 0.05', 'point a 0.02 -0.1', 'point b 0.02 0.1', 'line v1 a b', 'point d -0.02 -0.1', 'point e -0.02 0.1', 'line v2 d e', 'dim radius k #0'], ['5 mm']);
const bitten = trimEdge(crossed, 'k', 0.05, 0);                          // click the right-hand side, between the two lines: that part goes
assert.equal(of(bitten, 'circle').length, 0);
const arc = of(bitten, 'arc')[0];
assert.ok(arc && arc.cw === false);
assert.ok(bitten.items.some(i => i.t === 'dim' && i.kind === 'radius' && i.edge === arc.name), 'the radius dimension moved to the arc');
assert.equal(bitten.items.filter(i => i.t === 'online').length, 2);
assert.deepEqual(writeSketch(readSketch(writeSketch(bitten), bitten.dims)), writeSketch(bitten));
// the arc left is the part on the far side: its start is where it leaves the right-hand line, and it runs round the top-left
const start = point(bitten, arc.a), end = point(bitten, arc.b);
assert.ok(start[0] > 0 && end[0] > 0, 'both ends are where the lines cross the circle on the right');
assert.ok(start[1] > 0 && end[1] < 0, 'it runs from the upper crossing round the long way to the lower one');
// a circle with fewer than two crossings goes whole
assert.equal(of(trimEdge(readSketch(['point c 0 0', 'circle k c 0.05']), 'k', 0.05, 0), 'circle').length, 0);

// ---- trim an arc
const arcModel = readSketch(['point c 0 0', 'point a 0.05 0', 'point b -0.05 0', 'arc k1 c a b', 'point p 0.1 0.02', 'point q -0.1 0.02', 'line h p q']);   // the upper half, and a line across it at y = 0.02
const pieces = trimEdge(arcModel, 'k1', 0.0, 0.05);                      // click the top of the arc: the part above the line goes
assert.equal(of(pieces, 'arc').length, 2, 'two arcs remain, one at each end');
assert.ok(pieces.items.filter(i => i.t === 'arc').every(i => i.c === 'c' && i.cw === false));
assert.equal(pieces.items.filter(i => i.t === 'online' && i.b === 'h').length, 2);
const upper = trimEdge(arcModel, 'k1', 0.045, 0.01);                     // click low on the right: only that end goes
assert.equal(of(upper, 'arc').length, 1);
assert.equal(of(trimEdge(readSketch(['point c 0 0', 'point a 0.05 0', 'point b -0.05 0', 'arc k1 c a b']), 'k1', 0, 0.05), 'arc').length, 0, 'an arc that crosses nothing goes');

// ---- extend a line to a circle, and an arc to a line
const toCircle = extendEdge(readSketch(['point a 0 0.01', 'point b 0.05 0.01', 'line h a b', 'point c 0 0', 'circle k c 0.15']), 'h', 0.049, 0.01);
assert.ok(near(point(toCircle, 'b')[0], 0.1496663, 5), 'the end ran on until it met the circle');
assert.ok(toCircle.items.some(i => i.t === 'online' && i.a === 'b' && i.b === 'k'));
const grown = extendEdge(readSketch(['point c 0 0', 'point a 0.05 0', 'point b 0 0.05', 'arc k1 c a b', 'point p -0.1 0.02', 'point q 0.1 0.02', 'line h p q']), 'k1', 0.0, 0.05);
assert.ok(of(grown, 'arc').length === 1 && near(point(grown, 'b')[1], 0.02, 6), 'the arc end was brought round to meet the line');
assert.ok(grown.items.some(i => i.t === 'online' && i.a === 'b' && i.b === 'h'));
// circles cannot be extended, and an arc with nothing ahead stays
assert.equal(extendEdge(readSketch(['point c 0 0', 'circle k c 0.05']), 'k', 0.05, 0).items.length, 2);
const lonely = readSketch(['point c 0 0', 'point a 0.05 0', 'point b 0 0.05', 'arc k1 c a b']);
assert.equal(extendEdge(lonely, 'k1', 0, 0.05), lonely);

console.log('sketch curves ok');
void TAU;
