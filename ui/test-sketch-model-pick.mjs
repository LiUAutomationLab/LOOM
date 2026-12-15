// The Dimension tool on an edge or a corner of the part (gap audit 2026-12-13, DM-032, DM-134): when it picks, what it lights up, and what goes out again.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch } from './src/sketch/sketchModel.js';
import { clickOn, linkUsed, modelEdgeUnder, takesModelEdge, unusedSteps } from './src/sketch/sketchModelPick.js';

const at = { x: 100, y: 0, world: [100, 0] }, toScreen = p => p, dim = extra => takesModelEdge({ tool: 'dimension', at, ...extra });
test('a click of the Dimension tool takes an edge of the part only where a new thing can be measured', () => {
  assert.equal(dim(), true);
  assert.equal(dim({ draft: { a: 'p1' } }), true);
  assert.equal(dim({ draft: { placing: { edge: 'c1' } } }), true);
  assert.equal(dim({ draft: { placing: { a: 'p1', b: 'p2', line: 'l1' } } }), true);
  for (const draft of [{ a: 'p1', b: 'p2', place: true }, { placeAngle: {} }, { placeApart: {} }, { placeBetween: {} }, { placing: { a: 'p1', b: 'p2' } }, { placing: { a: 'p1', b: 'p2', line: 'l1', toLine: 'l1' } }])
    assert.equal(dim({ draft }), false, JSON.stringify(draft));
  assert.equal(dim({ prompt: { a: 'p1' } }), false);
  assert.equal(dim({ at: { ...at, noAuto: true } }), false);      // Ctrl places the value on top of an edge
  assert.equal(dim({ at: { ...at, point: { name: 'p1' } } }), false);
  assert.equal(takesModelEdge({ tool: 'line', at }), false);
});
test('a run starts on the part and goes on to it, and the click between places its row', () => {
  assert.equal(dim({ variant: 'baseline' }), true);
  assert.equal(dim({ variant: 'baseline', draft: { series: { count: 0, row: null } } }), false);
  assert.equal(dim({ variant: 'baseline', draft: { series: { count: 0, row: 4 } } }), true);
  assert.equal(dim({ variant: 'chain', draft: { series: { count: 2, row: null } } }), true);
});
test('a corner comes before the edge it is on', () => {
  const edges = [[[0, 0], [200, 0]], [[200, 0], [200, 90]]], corners = [[200, 0]];
  assert.equal(modelEdgeUnder(corners, edges, 197, 2, toScreen).kind, 'corner');
  const edge = modelEdgeUnder(corners, edges, 100, 5, toScreen);
  assert.deepEqual([edge.kind, edge.segment], ['edge', edges[0]]);
  assert.equal(modelEdgeUnder(corners, edges, 100, 20, toScreen), null);
});
test('what came in for a size that was not made goes out, and what is measured stays', () => {
  const link = 'face ref1 0 profile only p1', read = rows => { const model = readSketch(rows); return { ...model, items: model.items.map(item => item.name === 'ref1.p1' ? { ...item, linkedStatement: link } : item) }; };
  const before = readSketch(['point p1 0mm 0mm']), bare = read(['point p1 0mm 0mm', 'point ref1.p1 9mm 0mm fixed']), sized = read(['point p1 0mm 0mm', 'point ref1.p1 9mm 0mm fixed', 'dim dx p1 ref1.p1 #0']);
  assert.equal(linkUsed(bare, link), false);
  assert.equal(linkUsed(sized, link), true);
  assert.equal(unusedSteps(bare, [{ before, statement: link }], [before]), 1);
  assert.equal(unusedSteps(sized, [{ before, statement: link }], [before, bare]), 0);
  assert.equal(unusedSteps(bare, [{ before, statement: link }], [before, {}]), 0);      // something else was done since: nothing is taken back
  assert.deepEqual(clickOn(bare, 'ref1.p1', at, toScreen).point.name, 'ref1.p1');
});
