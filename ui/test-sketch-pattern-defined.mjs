import assert from 'node:assert/strict';
import test from 'node:test';
import { patternEdges, readSketch, writeSketch } from './src/sketch/sketchModel.js';

// Pass 14: a linked pattern left each copy's position along the zero step, and its radius, free ("4 degrees free" for a row of three holes).
const hole = () => readSketch(['point p4 10mm 10mm', 'circle c1 p4 3mm', 'dim diameter c1 #0', 'dim dx O p4 #1', 'dim dy O p4 #2'], ['6 mm', '10 mm', '10 mm']);

test('a linked row of holes keeps each copy level with the first and the same size', () => {
  const lines = writeSketch(patternEdges(hole(), ['c1'], 3, 0.02, 0, true));
  assert.ok(lines.includes('dim dx p4 p1 #3') && lines.includes('dim dx p1 p2 #3'), 'the step is one shared entry');
  assert.ok(lines.includes('horizontal p4 p1') && lines.includes('horizontal p1 p2'), 'level with its neighbour');
  assert.ok(lines.includes('equal c1 c2') && lines.includes('equal c2 c3'), 'the same radius');
});

test('a column steps up only: the copies stay upright', () => {
  const lines = writeSketch(patternEdges(hole(), ['c1'], 2, 0, 0.015, true));
  assert.ok(lines.includes('vertical p4 p1') && lines.some(text => /^dim dy p4 p1 #3$/.test(text)));
});

test('an unlinked pattern writes no rules', () => {
  const lines = writeSketch(patternEdges(hole(), ['c1'], 3, 0.02, 0, false));
  assert.equal(lines.some(text => /^(horizontal|vertical|equal)/.test(text)), false);
});
