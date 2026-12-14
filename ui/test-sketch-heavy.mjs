// P3: what a pointer move costs in the pure helpers of a heavy sketch (500 edges): snapping to an edge or crossing, the nearest point, the nearest edge, and
// the model queries a render makes. The React render itself (500 paths) needs a visible browser and is not measured here.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { edgeSnap, nearestEdgeOf, nearestPointOf } from './src/sketch/sketchInput.js';
import { addEdge, addPoint, edgesOf, emptySketch, movePoint, pointAt, pointsOf, readSketch, writeSketch } from './src/sketch/sketchModel.js';

const heavy = (count = 500) => {
  let m = emptySketch();
  for (let i = 0; i < count; i++) {
    const x = (i % 25) * 0.01, y = Math.floor(i / 25) * 0.01;
    let a, b, c;
    [m, a] = addPoint(m, x, y); [m, b] = addPoint(m, x + 0.008, y + 0.003);
    if (i % 5 === 0) { [m, c] = addPoint(m, x + 0.004, y); [m] = addEdge(m, 'circle', { c, r: 0.002 }); } else [m] = addEdge(m, 'line', { a, b });
  }
  return m;
};
const px = ([u, v]) => [u * 3000, -v * 3000];

test('a pointer move over 500 edges stays well inside a frame in the pure helpers', () => {
  const model = heavy(500), edges = edgesOf(model), points = pointsOf(model);
  assert.ok(edges.length >= 500);
  const byName = new Map(points.map(p => [p.name, p])), at = name => { const p = byName.get(name); return [p.u, p.v]; };
  const lineOf = edge => edge.t === 'circle' ? Array.from({ length: 49 }, (_, i) => { const c = at(edge.c); return [c[0] + edge.r * Math.cos(i / 48 * 2 * Math.PI), c[1] + edge.r * Math.sin(i / 48 * 2 * Math.PI)]; }) : [at(edge.a), at(edge.b)];
  const moves = 200, started = performance.now();
  for (let i = 0; i < moves; i++) {
    const x = (i * 37) % 700, y = -((i * 53) % 400);
    edgeSnap(edges, lineOf, x, y, px, 8);
    nearestEdgeOf(edges, lineOf, x, y, px, 8);
    nearestPointOf(points.map(p => ({ name: p.name, u: p.u, v: p.v })), x, y, px, 8);
  }
  const each = (performance.now() - started) / moves;
  console.log(`500 edges: ${each.toFixed(2)} ms per pointer move (snap + nearest edge + nearest point)`);
  assert.ok(each < 16, `${each} ms per move`);
});

test('hit tests that look points up with pointAt (as the editor does) stay fast on 500 edges, and see an edit', () => {
  const model = heavy(500), edges = edgesOf(model);
  const lineOf = edge => edge.t === 'circle' ? (c => [[c.u - edge.r, c.v], [c.u + edge.r, c.v]])(pointAt(model, edge.c)) : [pointAt(model, edge.a), pointAt(model, edge.b)].map(p => [p.u, p.v]);
  const moves = 100, started = performance.now();
  for (let i = 0; i < moves; i++) nearestEdgeOf(edges, lineOf, (i * 37) % 700, -((i * 53) % 400), px, 8);
  const each = (performance.now() - started) / moves;
  console.log(`500 edges, pointAt lookups: ${each.toFixed(2)} ms per nearest-edge test`);
  assert.ok(each < 5, `${each} ms`);
  const first = pointsOf(model)[0], moved = movePoint(model, first.name, 0.5, 0.5);
  assert.deepEqual([pointAt(moved, first.name).u, pointAt(moved, first.name).v], [0.5, 0.5]);
  assert.equal(pointAt(model, first.name).u, first.u);      // the old model still answers with the old place
  assert.equal(pointAt(model, 'nope'), undefined);
});

test('reading and writing a 500-edge sketch is fast', () => {
  const model = heavy(500), started = performance.now(), lines = writeSketch(model), back = readSketch(lines, model.dims);
  const took = performance.now() - started;
  console.log(`500 edges: write and read ${took.toFixed(1)} ms`);
  assert.equal(back.items.length, model.items.length);
  assert.ok(took < 200, `${took} ms`);
});
