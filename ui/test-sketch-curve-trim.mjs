// Corner, Inside and Outside trim with splines and ellipses (audit SK-033).
import assert from 'node:assert/strict';
import test from 'node:test';
import { cornerTrim, edgesOf, pointAt, readSketch, strayOf, trimBetween, trimEdge, writeSketch } from './src/sketch/sketchModel.js';

// a bow v = 0.02 - 50 u^2 for u from -20 to 20 mm, as the solver's outline; an ellipse 30 x 10 mm round O
const bow = Array.from({ length: 81 }, (_, i) => { const u = (i - 40) / 2000; return [u, 0.02 - 50 * u * u]; });
const oval = Array.from({ length: 721 }, (_, i) => [0.03 * Math.cos(i * Math.PI / 360), 0.01 * Math.sin(i * Math.PI / 360)]);
const BOW = ['point a -20mm 0', 'point t 0 20mm', 'point b 20mm 0', 'spline s a t b'];
const at = (model, name) => { const p = pointAt(model, name); return [p.u * 1000, p.v * 1000].map(x => Number(x.toFixed(2))); };
const splines = model => edgesOf(model).filter(row => row.t === 'spline');

test('a line between two curves: the part between them goes, or only that part stays', () => {
  const start = readSketch([...BOW, 'point c 0 0', 'ellipse e c 30mm 10mm', 'point p 5mm -30mm', 'point q 5mm 40mm', 'line l p q']), samples = { s: bow, e: oval };
  const between = trimBetween(start, 's', 'e', 'l', 'inside', [0.005, 0.014], samples), line = edgesOf(between).find(row => row.t === 'line');
  const ends = [at(between, line.a), at(between, line.b)].sort((x, y) => x[1] - y[1]);
  assert.deepEqual(ends, [[5, 9.86], [5, 18.75]]);
  assert.deepEqual(writeSketch(between).filter(row => row.startsWith('online')).map(row => row.split(' ')[2]).sort(), ['e', 's']);      // each end is held on its curve
  const outside = trimBetween(start, 's', 'e', 'l', 'outside', [0.005, 0.014], samples);
  assert.equal(edgesOf(outside).filter(row => row.t === 'line').length, 2);
  assert.equal(trimBetween(start, 's', 'e', 'l', 'inside', [0.005, 0.014]), start, 'nothing is cut without the outlines');
});
test('a spline between two lines', () => {
  const start = readSketch([...BOW, 'point p -10mm -5mm', 'point q -10mm 30mm', 'line l p q', 'point r 10mm -5mm', 'point w 10mm 30mm', 'line k r w']);
  const inside = trimBetween(start, 'l', 'k', 's', 'inside', [0, 0.02], { s: bow });
  assert.equal(splines(inside).length, 1);
  assert.deepEqual(splines(inside)[0].points.map(name => at(inside, name)), [[-10, 15], [0, 20], [10, 15]]);
  const outside = trimBetween(start, 'l', 'k', 's', 'outside', [0, 0.02], { s: bow });
  assert.deepEqual(splines(outside).map(row => row.points.map(name => at(outside, name))), [[[-20, 0], [-10, 15]], [[10, 15], [20, 0]]].map((two, i) => { const run = splines(outside)[i].points.map(name => at(outside, name)); assert.deepEqual([run[0], run.at(-1)], two); return run; }));
  assert.ok(strayOf(start, outside, { s: bow }) <= 1e-5, 'two ends alone would be a straight line');
});
test('a corner of a spline and a line: they share the point where they cross, and the clicked sides stay', () => {
  const start = readSketch([...BOW, 'point p 10mm -5mm', 'point q 10mm 10mm', 'line l p q']);      // the line is too short: it is made longer
  const made = cornerTrim(start, 's', [-0.01, 0.015], 'l', [0.01, 0], { s: bow }), spline = splines(made)[0], line = edgesOf(made).find(row => row.t === 'line');
  assert.equal(spline.points.at(-1), line.b);
  assert.deepEqual([at(made, line.a), at(made, line.b)], [[10, -5], [10, 15]]);
  const run = spline.points.map(name => at(made, name));
  assert.deepEqual([run[0], run.at(-1)], [[-20, 0], [10, 15]]); assert.ok(run.some(p => p[0] === 0 && p[1] === 20), 'its own point stays'); assert.ok(strayOf(start, made, { s: bow }) <= 1e-5);
  const two = cornerTrim(readSketch([...BOW, 'point c -20mm 20mm', 'point d 0 0', 'point e 20mm 20mm', 'spline z c d e']), 's', [0, 0.02], 'z', [-0.02, 0.02], { s: bow, z: bow.map(([u, v]) => [u, 0.02 - v]) });
  assert.equal(splines(two).length, 2);
  assert.equal(new Set(splines(two).flatMap(row => [row.points[0], row.points.at(-1)])).size, 3, 'the two splines share one end');
  assert.equal(cornerTrim(start, 's', [0, 0.02], 'l', [0.01, 0]), start);
});
test('Trim to closest stops at an ellipse', () => {
  const start = readSketch(['point c 0 0', 'ellipse e c 30mm 10mm', 'point p 0 -30mm', 'point q 0 30mm', 'line l p q']);
  const made = trimEdge(start, 'l', 0, 0, { e: oval });
  assert.deepEqual(edgesOf(made).filter(row => row.t === 'line').map(row => [at(made, row.a), at(made, row.b)]), [[[0, -30], [0, -10]], [[0, 10], [0, 30]]]);
});
