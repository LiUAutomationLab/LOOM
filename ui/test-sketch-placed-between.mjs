import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch, writeItem, placedTarget, placedLabelSpots, dimBase, PLACED_KINDS } from './src/sketch/sketchModel.js';

// Two parallel lines 20 mm apart (y = 0 and y = 20 mm) and a point above a sloping line: the "between" and "gap" dimensions keep where their value
// was put, as the other dimensions do (sketch leftover: between-dims stored no `at`).
const entities = ['point p1 0mm 0mm', 'point p2 40mm 0mm', 'point p3 0mm 20mm', 'point p4 40mm 20mm', 'line l1 p1 p2', 'line l2 p3 p4',
  'point p5 0mm 50mm', 'point p6 60mm 80mm', 'line l3 p5 p6', 'point p7 10mm 90mm'];

test('gap and between are placed kinds', () => {
  assert.ok(PLACED_KINDS.includes('gap') && PLACED_KINDS.includes('between'));
});

test('a between dimension is placed from the middle of the gap, saved as at and read back', () => {
  const model = readSketch(entities, []);
  assert.deepEqual(dimBase(model, { kind: 'between', a: 'l1', b: 'l2' }).map(c => Math.round(c * 1e6)), [20000, 10000]);
  const placed = placedTarget(model, { kind: 'between', a: 'l1', b: 'l2' }, [0.06, 0.01]);
  assert.deepEqual(placed.at.map(c => Math.round(c * 1e6)), [40000, 0]);
  const text = writeItem({ t: 'dim', kind: 'between', a: 'l1', b: 'l2', value: '#0', at: placed.at });
  assert.match(text, /^dim between l1 l2 #0 at 40(\.0)?mm 0(\.0)?mm$/);
  const back = readSketch([...entities, text], ['20 mm']), dim = back.items.find(item => item.t === 'dim');
  assert.equal(dim.kind, 'between');
  assert.deepEqual(dim.at.map(c => Math.round(c * 1e6)), [40000, 0]);
  assert.deepEqual(placedLabelSpots(back)[0].map(c => Math.round(c * 1e6)), [60000, 10000]);
});

test('a gap (point to a sloping line) is placed from the middle between the point and its foot', () => {
  const model = readSketch(entities, []), base = dimBase(model, { kind: 'gap', a: 'p7', b: 'l3' });
  // foot of (10, 90) on the line through (0, 50) and (60, 80): direction (2, 1)/sqrt5, foot at (24, 62); middle (17, 76)
  assert.deepEqual(base.map(c => Math.round(c * 1e6)), [17000, 76000]);
  const placed = placedTarget(model, { kind: 'gap', a: 'p7', b: 'l3' }, [0.02, 0.08]);
  assert.deepEqual(placed.at.map(c => Math.round(c * 1e6)), [3000, 4000]);
});
