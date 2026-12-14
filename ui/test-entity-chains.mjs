import assert from 'node:assert/strict';
import test from 'node:test';
import { tangentEdgeChain, groupEdges } from './src/entityChains.js';

test('the tangent chain goes straight on through a junction, not up the branch', () => {
  const pos = [0,0,0, 1,0,0,   1,0,0, 2,0,0,   1,0,0, 1,1,0];   // a line, one straight on, a branch at x = 1
  assert.deepEqual(tangentEdgeChain(pos, 0).sort(), [0, 1]);
  assert.deepEqual(tangentEdgeChain(pos, 2), [2]);                // the branch turns 90 degrees: nothing carries on
  assert.deepEqual(tangentEdgeChain(pos, 9), []);
});

test('a smooth arc of segments is one chain', () => {
  const pos = [], n = 20;
  for (let i = 0; i < n; i++) { const a = i / n * Math.PI, b = (i + 1) / n * Math.PI; pos.push(Math.cos(a), Math.sin(a), 0, Math.cos(b), Math.sin(b), 0); }
  assert.equal(tangentEdgeChain(pos, 7).length, n);
});

test('segments split into edges at corners', () => {
  const bent = [0,0,0, 1,0,0,  1,0,0, 1,1,0,  1,1,0, 0,1,0];
  assert.equal(groupEdges(bent, [0, 1, 2]).length, 3);
  assert.equal(groupEdges([0,0,0, 1,0,0, 1,0,0, 2,0,0], [0, 1]).length, 1);
});
