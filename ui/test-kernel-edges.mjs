import assert from 'node:assert/strict';
import test from 'node:test';
import { segmentFaces, kernelEdgeChain, kernelEdgeCount, tangentEdgeChain } from './src/entityChains.js';

// Three segments end to end, almost straight on: the first two lie between faces 0 and 1 (a straight edge), the third between faces 0 and 2 (the arc of a rounded
// corner that starts tangent to it). One drawn line, two edges of the solid.
const positions = new Float32Array([0, 0, 0, 1, 0, 0, 1, 0, 0, 2, 0, 0, 2, 0, 0, 3, 0.05, 0]);
const key = (x, y, z) => `${Math.round(x * 1e6)},${Math.round(y * 1e6)},${Math.round(z * 1e6)}`;
const side = (a, b) => { const p = key(...a), q = key(...b); return p < q ? `${p}|${q}` : `${q}|${p}`; };
const byEdge = new Map([[side([0, 0, 0], [1, 0, 0]), [0, 1]], [side([1, 0, 0], [2, 0, 0]), [1, 0]], [side([2, 0, 0], [3, 0.05, 0]), [0, 2]]]);

test('a segment knows the two faces either side of it', () => {
  assert.equal(segmentFaces(positions, 0, byEdge), '0,1');
  assert.equal(segmentFaces(positions, 1, byEdge), '0,1');
  assert.equal(segmentFaces(positions, 2, byEdge), '0,2');
});

test('a picked straight edge stops where the tangent arc starts', () => {
  assert.deepEqual(kernelEdgeChain(positions, 0, byEdge).sort(), [0, 1]);
  assert.deepEqual(kernelEdgeChain(positions, 2, byEdge), [2]);
});

test('the smooth run a fillet carries on along holds two edges of the solid', () => {
  const run = tangentEdgeChain(positions, 0);
  assert.deepEqual([...run].sort(), [0, 1, 2]);
  assert.equal(kernelEdgeCount(positions, run, byEdge), 2);
});

test('without face information the caller falls back (an empty chain)', () => {
  assert.deepEqual(kernelEdgeChain(positions, 0, new Map()), []);
});
