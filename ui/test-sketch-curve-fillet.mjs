// A fillet between any two shapes (audit SK-039). Each result is measured: the arc's radius, where it touches, and that it is square to its centre there.
import assert from 'node:assert/strict';
import test from 'node:test';
import { edgesOf, pointAt, readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { filletBetween } from './src/sketch/sketchCurveFillet.js';

const at = (model, name) => { const p = pointAt(model, name); return [p.u * 1000, p.v * 1000]; };
const near = (p, q, tol = 1e-6) => assert.ok(Math.hypot(p[0] - q[0], p[1] - q[1]) < tol, `${p} is not ${q}`);
const arcOf = made => { const arc = edgesOf(made.model).find(row => row.name === made.arc); return { arc, c: at(made.model, arc.c), a: at(made.model, arc.a), b: at(made.model, arc.b) }; };

test('a line and a circle: the line ends where the arc starts, the circle stays whole', () => {
  const start = readSketch(['point c 0 0', 'circle k c 20mm', 'point p -60mm 0', 'point q 60mm 0', 'line l p q']);
  const made = filletBetween(start, { name: 'l', world: [0.05, 0] }, { name: 'k', world: [0.014, 0.014] }, 0.005, '5 mm');
  const { arc, c, a, b } = arcOf(made), x = Math.sqrt(25 * 25 - 25);      // the centre: 5 mm above the line, 25 mm from the circle's centre
  near(c, [x, 5]); near(a, [x, 0]); near(b, [x * 0.8, 4]);
  const rows = writeSketch(made.model);
  assert.ok(rows.includes(`tangent l ${arc.name}`) && rows.includes(`tangent k ${arc.name} ${arc.b}`) && rows.includes(`online ${arc.b} k`) && rows.includes('circle k c 20mm'), rows.join('\n'));
  assert.deepEqual([made.model.dims, rows.at(-1)], [['5 mm'], `dim radius ${arc.name} #0`]);
  const line = edgesOf(made.model).find(row => row.name === 'l');
  assert.deepEqual([line.a, line.b], [arc.a, 'q'], 'the clicked side stays');
});
test('a corner where three lines meet: the two that were clicked are rounded, the third stays', () => {
  const start = readSketch(['point o 0 0', 'point p 40mm 0', 'point q 0 40mm', 'point w -40mm 0', 'line l o p', 'line k o q', 'line m o w']);
  const made = filletBetween(start, { name: 'l', world: [0.02, 0] }, { name: 'k', world: [0, 0.02] }, 0.006, '6 mm'), { c, a, b } = arcOf(made);
  near(c, [6, 6]); near(a, [6, 0]); near(b, [0, 6]);
  assert.deepEqual(at(made.model, edgesOf(made.model).find(row => row.name === 'm').a), [0, 0]);
});
test('a line and a spline: the spline ends on the arc', () => {
  const bow = Array.from({ length: 401 }, (_, i) => { const u = (i - 200) / 10000; return [u, 0.02 - 50 * u * u]; });
  const start = readSketch(['point a -20mm 0', 'point t 0 20mm', 'point b 20mm 0', 'spline s a t b', 'point p 0 5mm', 'point q 40mm 5mm', 'line l p q']);
  const made = filletBetween(start, { name: 's', world: [0, 0.02] }, { name: 'l', world: [0.002, 0.005] }, 0.003, '3 mm', { s: bow }), { arc, c, a, b } = arcOf(made);
  assert.ok(Math.abs(c[1] - 8) < 1e-6 && Math.abs(Math.hypot(a[0] - c[0], a[1] - c[1]) - 3) < 1e-3, `${c} ${a}`);
  assert.ok(Math.abs(a[1] - (20 - 0.05 * a[0] ** 2)) < 2e-3 && Math.abs(b[1] - 5) < 1e-9);
  const spline = edgesOf(made.model).find(row => row.t === 'spline');
  assert.equal(spline.points.at(-1), arc.a);
  assert.ok(writeSketch(made.model).includes(`tangent ${spline.name} ${arc.name} ${arc.a}`));
});
test('a radius that cannot touch both is said', () => {
  const start = readSketch(['point c 0 0', 'circle k c 20mm', 'point p -60mm 50mm', 'point q 60mm 50mm', 'line l p q']);
  assert.match(filletBetween(start, { name: 'l', world: [0, 0.05] }, { name: 'k', world: [0, 0.02] }, 0.005, '5 mm').error, /another radius/);
  assert.ok(filletBetween(start, { name: 'l', world: [0.05, 0.05] }, { name: 'k', world: [0, 0.02] }, 0.02, '20 mm').model);
});
