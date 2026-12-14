import assert from 'node:assert/strict';
import { test } from 'node:test';
import { dragExtend, readSketch } from './src/sketch/sketchModel.js';

const wall = readSketch(['point a 0 0', 'point b 0.05 0', 'point c 0.1 -0.05', 'point d 0.1 0.05', 'line h a b', 'line w c d']);
const spot = (model, name) => { const p = model.items.find(i => i.t === 'point' && i.name === name); return [Math.round(p.u * 1e6) / 1e6 + 0, Math.round(p.v * 1e6) / 1e6 + 0]; };

test('Trim to closest, dragged outward from the end that is nearest: the line runs on to the next shape', () => {
  const out = dragExtend(wall, 'h', [0.045, 0], [0.07, 0.002]);
  assert.deepEqual(spot(out, 'b'), [0.1, 0]);
  assert.deepEqual(spot(out, 'a'), [0, 0]);
  assert.ok(out.items.some(item => item.t === 'online'), 'held on the wall');
});

test('the other end extends when it is the nearer one', () => {
  const left = readSketch(['point a 0.05 0', 'point b 0.09 0', 'point c 0 -0.05', 'point d 0 0.05', 'line h a b', 'line w c d']);
  const out = dragExtend(left, 'h', [0.06, 0], [0.01, 0]);
  assert.deepEqual(spot(out, 'a'), [0, 0]);
});

test('a drag across or back inward, or toward nothing, leaves the sketch alone', () => {
  assert.equal(dragExtend(wall, 'h', [0.045, 0], [0.045, 0.03]), wall);
  assert.equal(dragExtend(wall, 'h', [0.045, 0], [0.02, 0]), wall);
  const alone = readSketch(['point a 0 0', 'point b 0.05 0', 'line h a b']);
  assert.equal(dragExtend(alone, 'h', [0.045, 0], [0.07, 0]), alone);
  assert.equal(dragExtend(wall, 'nope', [0, 0], [1, 0]), wall);
});
