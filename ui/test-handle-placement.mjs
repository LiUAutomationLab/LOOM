// The screen handle's ring stays reachable: not under the open module panel (browser pass d4, 21 Nov).
import assert from 'node:assert/strict';
import test from 'node:test';
import { placeScreenHandle } from './src/handlePlacement.js';

const size = [1024, 700], panel = { left: 292, top: 60, right: 525, bottom: 600 };
const hidden = ([x, y]) => x + 12 + 78 > panel.left && x - 12 < panel.right && y + 12 > panel.top && y - 12 < panel.bottom;

test('with no panel the ring keeps the default offset', () => {
  assert.deepEqual(placeScreenHandle([400, 300], size, null), [464, 274]);
});

test('a default spot under the panel moves out from under it', () => {
  const from = [250, 300], point = placeScreenHandle(from, size, panel);
  assert.ok(hidden([from[0] + 64, from[1] - 26]), 'the default spot is covered');
  assert.ok(!hidden(point), `ring at ${point} is clear of the panel`);
});

test('an anchor inside the panel region still gets a reachable ring, inside the view', () => {
  const point = placeScreenHandle([400, 300], size, panel);
  assert.ok(!hidden(point) && point[0] >= 0 && point[0] + 78 <= size[0] && point[1] >= 0 && point[1] <= size[1], `ring at ${point}`);
});

test('near the right edge the ring flips to the left of its anchor', () => {
  const [x] = placeScreenHandle([1000, 300], size, null);
  assert.ok(x < 1000);
});
