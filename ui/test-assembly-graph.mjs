// The assembly tree of the knowledge graph: its items, their quantities and where they stand.
import test from 'node:test';
import assert from 'node:assert/strict';
import { COLUMN, ROW, foldable, foldedAtFirst, treeItems, treePlaces } from './src/assemblyGraph.js';

const parts = { A: { name: 'A', kind: 'assembly', uses: [{ path: 'B', count: 2 }, { path: 'C', count: null }] }, B: { name: 'B', kind: 'assembly', uses: [{ path: 'C', count: 4 }, { path: 'A', count: 1 }] }, C: { name: 'C', kind: 'part', uses: [] } };
const found = { main: 'A', parts };

test('the tree goes to any depth, multiplies the quantities, and stops at an assembly inside itself', () => {
  assert.deepEqual(treeItems(found).map(item => [item.path, item.depth, item.count, item.total]), [['A', 0, 1, 1], ['B', 1, 2, 2], ['C', 2, 4, 8], ['A', 2, 1, 2], ['C', 1, null, null]]);
  assert.deepEqual(treeItems({ main: null, parts: {} }), []);
});

test('a folded assembly keeps its own row', () => {
  assert.deepEqual(foldable(found), ['A|B']);
  assert.deepEqual(treeItems(found, new Set(['A|B'])).map(item => [item.path, item.more, item.open]), [['A', true, true], ['B', true, false], ['C', false, false]]);
});

test('each item has a place of its own, an assembly in the middle of what it holds', () => {
  const places = treePlaces(treeItems(found));
  assert.deepEqual(places['A|B|C'], { x: 2 * COLUMN, y: 0 });
  assert.equal(places['A|B'].y, ROW / 2);
  assert.equal(new Set(Object.values(places).map(at => `${at.x},${at.y}`)).size, 5);
});

test('a kind the page does not know yet is still drawn and counted', () => {
  const items = treeItems({ main: 'A', parts: { A: { name: 'A', kind: 'assembly', uses: [{ path: 'W', count: 2 }] }, W: { name: 'W', kind: 'something new', uses: [{ path: 'P', count: 3 }] } } });
  assert.deepEqual(items.map(item => [item.kind, item.total]), [['assembly', 1], ['something new', 2], ['part', 6]]);
});

test('a welded assembly is one item, folded at first; the main one never is', () => {
  const welded = { main: 'A', parts: { A: { name: 'A', kind: 'welded', uses: [{ path: 'W', count: 2 }] }, W: { name: 'W', kind: 'welded', uses: [{ path: 'P', count: 3 }] } } };
  assert.deepEqual(foldedAtFirst(welded), ['A|W']);
  assert.deepEqual(treeItems(welded, new Set(foldedAtFirst(welded))).map(item => [item.path, item.count]), [['A', 1], ['W', 2]]);
  assert.deepEqual(foldedAtFirst(found), []);
});
