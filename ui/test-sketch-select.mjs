import assert from 'node:assert/strict';
import test from 'node:test';
import { conflictNames, isMarquee, marqueeHits, segmentCrossesBox, selectionAfterBox, boxModes } from './src/sketch/sketchSelect.js';

test('boxModes: Ctrl alone inverts, Shift adds, both add (browser pass: a Ctrl box did not invert)', () => {
  assert.deepEqual(boxModes({ ctrlKey: true }), { additive: false, invert: true });
  assert.deepEqual(boxModes({ metaKey: true }), { additive: false, invert: true });
  assert.deepEqual(boxModes({ shiftKey: true }), { additive: true, invert: false });
  assert.deepEqual(boxModes({ shiftKey: true, ctrlKey: true }), { additive: true, invert: false });
  assert.deepEqual(boxModes({}), { additive: false, invert: false });
});

// a unit of sketch space is a pixel here, so the arithmetic can be read off
const toScreen = ([u, v]) => [u, v];
const points = [{ name: 'p1', u: 10, v: 10 }, { name: 'p2', u: 90, v: 10 }, { name: 'p3', u: 90, v: 90 }, { name: 'p4', u: 300, v: 300 }];
const edges = [{ name: 'e1', a: 'p1', b: 'p2' }, { name: 'e2', a: 'p2', b: 'p3' }, { name: 'long', a: 'p1', b: 'p4' }];
const lines = { e1: [[10, 10], [90, 10]], e2: [[90, 10], [90, 90]], long: [[10, 10], [300, 300]] };
const lineOf = edge => lines[edge.name];
const model = { points, edges, lineOf, toScreen };

test('a window (left to right) takes what lies wholly inside, a crossing (right to left) what it touches', () => {
  const window = marqueeHits({ x0: 0, y0: 0, x1: 100, y1: 50 }, model);
  assert.equal(window.mode, 'window');
  assert.deepEqual(window.points, ['p1', 'p2']);
  assert.deepEqual(window.edges, ['e1']);                       // e2 runs below the box, long leaves it
  const crossing = marqueeHits({ x0: 100, y0: 50, x1: 0, y1: 0 }, model);
  assert.equal(crossing.mode, 'crossing');
  assert.deepEqual(crossing.points, ['p1', 'p2']);
  assert.deepEqual(crossing.edges.sort(), ['e1', 'e2', 'long']);   // e2 and long cross the box
});

test('a crossing catches a line that passes through the box with both ends outside', () => {
  assert.equal(segmentCrossesBox([0, 50], [200, 50], 80, 40, 120, 60), true);
  assert.equal(segmentCrossesBox([0, 0], [200, 0], 80, 40, 120, 60), false);
  assert.equal(segmentCrossesBox([100, 0], [100, 200], 80, 40, 120, 60), true);
  assert.equal(segmentCrossesBox([0, 100], [100, 0], 80, 40, 120, 60), false);
  const through = marqueeHits({ x0: 160, y0: 160, x1: 140, y1: 140 }, model);   // nothing but the middle of the long line
  assert.deepEqual([through.points, through.edges], [[], ['long']]);
});

test('a tiny box is a click, and a box adds with Shift or replaces without', () => {
  assert.equal(isMarquee({ x0: 5, y0: 5, x1: 7, y1: 6 }), false);
  assert.equal(isMarquee({ x0: 5, y0: 5, x1: 60, y1: 6 }), true);
  const hits = { points: ['p1'], edges: ['e1'] };
  assert.deepEqual([...selectionAfterBox(new Set(['p:p9']), hits, true)].sort(), ['e:e1', 'p:p1', 'p:p9']);
  assert.deepEqual([...selectionAfterBox(new Set(['p:p9']), hits, false)].sort(), ['e:e1', 'p:p1']);
  assert.deepEqual([...selectionAfterBox(new Set(['p:p1', 'p:p9']), hits, false, true)].sort(), ['e:e1', 'p:p9']);      // Ctrl: what was selected leaves, the rest joins
});

test('the geometry named in repeated or failing rules is the geometry in conflict', () => {
  const known = new Set(['p1', 'p2', 'e1', 'e2', 'body']);
  assert.deepEqual([...conflictNames(['parallel e1 e2', 'horizontal e1', 'length e1 = 40 mm'], known)].sort(), ['e1', 'e2']);
  assert.deepEqual([...conflictNames(['coincident p1 p2 (cannot be met)', 'fix nothing'], known)].sort(), ['p1', 'p2']);
  assert.equal(conflictNames([], known).size, 0);
  assert.equal(conflictNames(undefined, known).size, 0);
});
