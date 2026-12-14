import assert from 'node:assert/strict';
import { readSketch, trimEdge, writeSketch } from './src/sketch/sketchModel.js';

const point = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [Math.round(p.u * 1e6) / 1e6, Math.round(p.v * 1e6) / 1e6]; };
const splines = model => model.items.filter(i => i.t === 'spline');
// a spline through three points; its outline stands in for what the solver samples (straight runs between the points)
const outline = pts => pts.flatMap((p, i) => i === 0 ? [p] : Array.from({ length: 10 }, (_, k) => [p[0] * (k + 1) / 10 + pts[i - 1][0] * (9 - k) / 10, p[1] * (k + 1) / 10 + pts[i - 1][1] * (9 - k) / 10]));
const points = [[0, 0], [0.05, 0.03], [0.1, 0]];
const samples = outline(points);
const model = readSketch(['point a 0 0', 'point b 0.05 0.03', 'point c 0.1 0', 'spline s a b c', 'point p 0.075 -0.1', 'point q 0.075 0.1', 'line v p q']);

// a vertical line crosses the second run: click right of it and that end goes
const rightGone = trimEdge(model, 's', 0.095, 0.005, samples);
assert.equal(splines(rightGone).length, 1);
const left = splines(rightGone)[0];
assert.deepEqual(left.points.slice(0, 2).map(name => point(rightGone, name)), [[0, 0], [0.05, 0.03]]);
assert.equal(left.points.length, 3, 'the two control points before the cut, then the cut');
const end = point(rightGone, left.points.at(-1));
assert.ok(Math.abs(end[0] - 0.075) < 1e-6, 'the new end sits on the line it was cut at');
assert.ok(rightGone.items.some(i => i.t === 'online' && i.b === 'v' && i.a === left.points.at(-1)));
assert.equal(rightGone.items.some(i => i.t === 'point' && i.name === 'c'), false, 'the point beyond the cut is gone');
assert.deepEqual(writeSketch(readSketch(writeSketch(rightGone))), writeSketch(rightGone));

// click on the left side: the right part is what stays
const leftGone = trimEdge(model, 's', 0.02, 0.012, samples);
const rest = splines(leftGone)[0];
assert.equal(rest.points.length, 2, 'the cut, then the one control point after it');
assert.equal(point(leftGone, rest.points.at(-1))[0], 0.1);

// a spline that crosses nothing goes whole; without an outline nothing happens
assert.equal(splines(trimEdge(readSketch(['point a 0 0', 'point b 0.05 0.03', 'spline s a b']), 's', 0.02, 0.01, outline([[0, 0], [0.05, 0.03]]))).length, 0);
assert.equal(trimEdge(model, 's', 0.095, 0.005), model);
// a closed spline is not cut
const ring = readSketch(['point a 0 0', 'point b 0.05 0.03', 'point c 0.1 0', 'spline s a b c a', 'point p 0.075 -0.1', 'point q 0.075 0.1', 'line v p q']);
assert.equal(trimEdge(ring, 's', 0.095, 0.005, outline([...points, [0, 0]])), ring);
console.log('spline trim ok');
