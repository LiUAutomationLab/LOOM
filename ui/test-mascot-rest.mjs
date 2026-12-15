// The 3D helper figure stands still when nothing happens (it took 9 cores on a PC without a graphics card).
import test from 'node:test';
import assert from 'node:assert/strict';
import { resting } from './src/help/mascotRest.js';

const figure = { mood: 'idle', since: 0, blink: false };
test('it rests 8 s after the last change and the last pointer move', () => {
  assert.equal(resting(figure, 5000, 0), false);
  assert.equal(resting(figure, 9000, 0), true);
  assert.equal(resting(figure, 9000, 8000), false);      // the head follows the pointer
  assert.equal(resting({ ...figure, since: 8500 }, 9000, 0), false);      // a new mood plays
});
test('it still blinks, and opens its eyes again', () => {
  assert.equal(resting({ ...figure, blink: true }, 20000, 0), false);
  assert.equal(resting({ ...figure, blinkedAt: 19900 }, 20000, 0), false);
  assert.equal(resting({ ...figure, blinkedAt: 19000 }, 20000, 0), true);
});
test('thinking and talking go on until they end', () => {
  for (const mood of ['thinking', 'talking']) assert.equal(resting({ ...figure, mood }, 99000, 0), false);
});
