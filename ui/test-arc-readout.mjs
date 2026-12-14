import assert from 'node:assert/strict';
import test from 'node:test';
import { liveReadout } from './src/sketch/sketchTyped.js';

test('a three-point arc says its radius and sweep while the third point moves', () => {
  const text = liveReadout('arc', {}, { a: { at: [0.05, 0] }, b: { at: [-0.05, 0] } }, [0, 0.05]);      // half a circle of radius 50 mm, over the top
  assert.match(text, /^R 50 mm {2}∠ 180°$/);
  const quarter = liveReadout('arc', {}, { a: { at: [0.05, 0] }, b: { at: [0, 0.05] } }, [0.05 * Math.SQRT1_2, 0.05 * Math.SQRT1_2]);
  assert.match(quarter, /^R 50 mm {2}∠ 90°$/);
  assert.equal(liveReadout('arc', {}, { a: { at: [0, 0] }, b: { at: [0.02, 0] } }, [0.04, 0]), null);       // in a line: no arc
});

test('a centre arc says its radius and how far the pointer has swept from the start', () => {
  const text = liveReadout('arc', { arc: 'centre' }, { centre: { at: [0, 0] }, start: { at: [0.03, 0] } }, [0, 0.03]);
  assert.match(text, /^R 30 mm {2}∠ 90°$/);
});

test('the tangent arc of the line tool says its radius and sweep', () => {
  const draft = { start: { name: 'p2' }, arcMode: true, startAt: [0, 0], tangent: [1, 0] };
  const text = liveReadout('line', {}, draft, [0.02, 0.02]);       // leaves going right, ends up and to the right: a quarter circle of radius 20 mm
  assert.match(text, /^R 20 mm {2}∠ 90°$/);
  assert.equal(liveReadout('line', {}, { ...draft, startAt: [0, 0] }, [0.05, 0]), null);                  // straight ahead: no arc
});
