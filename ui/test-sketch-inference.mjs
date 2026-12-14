import assert from 'node:assert/strict';
import test from 'node:test';
import { POINTER_LABELS, closestOnPolyline, directionSnap, edgeSnap, pointerKind, segmentIntersection, touchingEdges } from './src/sketch/sketchInput.js';

const toScreen = ([u, v]) => [u, v];
const lines = { h: [[0, 100], [200, 100]], v: [[100, 0], [100, 200]], far: [[0, 500], [200, 500]] };
const edges = Object.keys(lines).map(name => ({ name }));
const lineOf = edge => lines[edge.name];

test('the closest point of a polyline', () => {
  assert.deepEqual(closestOnPolyline([[0, 0], [100, 0]], 50, 7), { at: [50, 0], d: 7 });
  assert.deepEqual(closestOnPolyline([[0, 0], [100, 0]], 150, 0).at, [100, 0]);          // past the end: the end
  assert.equal(closestOnPolyline([[5, 5]], 0, 0), null);
});

test('two segments cross inside both or not at all', () => {
  assert.deepEqual(segmentIntersection([0, 100], [200, 100], [100, 0], [100, 200]), [100, 100]);
  assert.equal(segmentIntersection([0, 100], [50, 100], [100, 0], [100, 200]), null);   // would cross if extended
  assert.equal(segmentIntersection([0, 0], [100, 0], [0, 10], [100, 10]), null);        // parallel
});

test('near one edge the pointer is on that edge, near two it is on their crossing', () => {
  const one = edgeSnap(edges, lineOf, 40, 106, toScreen, 12);
  assert.deepEqual(one.edges.map(e => e.name), ['h']);
  assert.deepEqual(one.edges[0].at, [40, 100]);
  assert.equal(one.crossing, null);
  const two = edgeSnap(edges, lineOf, 104, 96, toScreen, 12);
  assert.deepEqual(two.edges.map(e => e.name).sort(), ['h', 'v']);
  assert.deepEqual(two.crossing, [100, 100]);
  assert.equal(edgeSnap(edges, lineOf, 40, 300, toScreen, 12), null);
  const lone = edgeSnap(edges, lineOf, 60, 106, toScreen, 12);                           // 40 px from the other line: no crossing
  assert.equal(lone.crossing, null);
});

test('what the pointer is on, in order: point, centre, midpoint, crossing, edge, body, guides', () => {
  const centres = new Set(['c1']);
  assert.equal(pointerKind({ point: { name: 'p1' } }, centres), 'point');
  assert.equal(pointerKind({ point: { name: 'c1' } }, centres), 'centre');
  assert.equal(pointerKind({ midpoint: [0, 0], onEdges: ['h'] }, centres), 'midpoint');
  assert.equal(pointerKind({ crossing: [1, 1], onEdges: ['h', 'v'] }, centres), 'intersection');
  assert.equal(pointerKind({ onEdges: ['h'] }, centres), 'edge');
  assert.equal(pointerKind({ onBody: { at: [0, 0] } }, centres), 'body');
  assert.equal(pointerKind({ guides: [{ axis: 'u' }, { axis: 'v' }] }, centres), 'aligned');
  assert.equal(pointerKind({ guides: [{ axis: 'u' }] }, centres), 'vertical');
  assert.equal(pointerKind({ guides: [{ axis: 'v' }] }, centres), 'horizontal');
  assert.equal(pointerKind({ guides: [] }, centres), null);
  assert.equal(pointerKind(null), null);
  for (const kind of ['point', 'centre', 'midpoint', 'intersection', 'edge', 'body', 'aligned', 'vertical', 'horizontal']) assert.ok(POINTER_LABELS[kind]);
});

const points = { A: [0, 0], B: [0, 100], C: [0, 0], D: [50, 0], P: [80, 50] };
const pointOf = name => points[name] || null;
const rows = [{ name: 'L', t: 'line', a: 'A', b: 'B' }, { name: 'arc1', t: 'arc', a: 'D', b: 'C', c: 'C' }, { name: 'far', t: 'line', a: 'P', b: 'P' }];

test('a start point touches the edges it ends or was made on', () => {
  assert.deepEqual(touchingEdges(rows, { name: 'B' }, pointOf).map(e => e.name), ['L']);
  assert.deepEqual(touchingEdges(rows, { name: 'D' }, pointOf).map(e => [e.name, e.kind]), [['arc1', 'round']]);
  assert.deepEqual(touchingEdges(rows, { onEdges: ['L'] }, pointOf).map(e => e.name), ['L']);
  assert.deepEqual(touchingEdges(rows, { at: [1, 1] }, pointOf), []);
});

test('held square to a line, the pointer snaps perpendicular', () => {
  const touching = touchingEdges(rows, { name: 'B' }, pointOf);                          // the vertical line L ends at B = (0, 100)
  const hit = directionSnap(points.B, [80, 103], touching, toScreen);
  assert.equal(hit.kind, 'perpendicular'); assert.equal(hit.edge, 'L');
  assert.ok(Math.abs(hit.point[0] - 80) < 1e-9 && Math.abs(hit.point[1] - 100) < 1e-9);
  assert.equal(directionSnap(points.B, [-80, 98], touching, toScreen).point[0], -80);     // the other way round as well
  assert.equal(directionSnap(points.B, [80, 130], touching, toScreen), null);             // too far off square
  assert.equal(directionSnap(points.B, [10, 100], touching, toScreen), null);             // too close to the start
});

test('along the tangent of a circle or arc, the pointer snaps tangent', () => {
  const touching = touchingEdges(rows, { name: 'D' }, pointOf);                          // the arc centred on the origin, starting at (50, 0)
  const hit = directionSnap(points.D, [52, 60], touching, toScreen);
  assert.equal(hit.kind, 'tangent'); assert.equal(hit.edge, 'arc1');
  assert.ok(Math.abs(hit.point[0] - 50) < 1e-9 && Math.abs(hit.point[1] - 60) < 1e-9);
  assert.equal(directionSnap(points.D, [90, 60], touching, toScreen), null);
});

test('the nearest direction wins, and the pointer names it', () => {
  const both = [{ name: 'L', kind: 'line', a: [0, 0], b: [0, 100] }, { name: 'arc1', kind: 'round', c: [0, 100] }];   // a vertical line and an arc about its end
  const hit = directionSnap([0, 100], [60, 102], both, toScreen);
  assert.ok(['perpendicular', 'tangent'].includes(hit.kind));
  assert.equal(pointerKind({ direction: { kind: 'perpendicular' } }), 'perpendicular');
  assert.equal(pointerKind({ direction: { kind: 'tangent' }, guides: [{ axis: 'u' }] }), 'tangent');
  assert.equal(pointerKind({ direction: { kind: 'tangent' }, onEdges: ['L'] }), 'edge');
  assert.ok(POINTER_LABELS.perpendicular && POINTER_LABELS.tangent);
});
