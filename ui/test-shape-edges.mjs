import test from 'node:test';
import assert from 'node:assert/strict';
import { shapeEdgeSegments } from './src/shapeEdges.js';

const faces = list => {   // [[points, triangles]] -> positions, index, faceEnds; every face has its own copy of its points, as the kernel writes them
  const positions = [], index = [], ends = [];
  for (const [points, triangles] of list) { const base = positions.length / 3; points.forEach(p => positions.push(...p)); triangles.forEach(t => index.push(...t.map(i => i + base))); ends.push(index.length / 3); }
  return [positions, index, ends];
};
const quad = (a, b, c, d) => [[a, b, c, d], [[0, 1, 2], [0, 2, 3]]];

test('two faces at a right angle share one line, and the open borders are drawn', () => {
  const segments = shapeEdgeSegments(...faces([quad([0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]), quad([0, 0, 0], [0, 0, 1], [1, 0, 1], [1, 0, 0])]));
  assert.equal(segments.length / 6, 7);
});

test('two faces in one plane have no line between them', () => {
  const segments = shapeEdgeSegments(...faces([quad([0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]), quad([1, 0, 0], [2, 0, 0], [2, 1, 0], [1, 1, 0])]));
  assert.equal(segments.length / 6, 6);
});

test('a crease inside one face is never a line (a sliver that folds over)', () => {
  const points = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.5, 0.5, 0.2]];
  const segments = shapeEdgeSegments(...faces([[points, [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]]]]));
  assert.equal(segments.length / 6, 4);
});

test('points of a shared edge that differ by a rounding are one edge', () => {
  const e = 4e-9, segments = shapeEdgeSegments(...faces([quad([0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]), quad([1 + e, -e, 0], [2, 0, 0], [2, 1, 0], [1 - e, 1 + e, 0])]));
  assert.equal(segments.length / 6, 6);
});

test('the seam of a round face is not drawn', () => {
  const n = 25, points = [], triangles = [];
  for (let i = 0; i <= n; i++) { const a = i / n * 2 * Math.PI; points.push([Math.cos(a), Math.sin(a), 0], [Math.cos(a), Math.sin(a), 1]); }
  for (let i = 0; i < n; i++) triangles.push([2 * i, 2 * i + 2, 2 * i + 1], [2 * i + 1, 2 * i + 2, 2 * i + 3]);
  assert.equal(shapeEdgeSegments(...faces([[points, triangles]])).length / 6, 2 * n);   // the two rims only
});

test('a mesh that does not say its faces gets null', () => {
  assert.equal(shapeEdgeSegments([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2], undefined), null);
  assert.equal(shapeEdgeSegments([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 1, 2], [5]), null);
});
