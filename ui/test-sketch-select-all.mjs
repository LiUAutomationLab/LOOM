import assert from 'node:assert/strict';
import { test } from 'node:test';
import { allKeys, invertKeys, rememberSelection } from './src/sketch/sketchSelect.js';

// Select All, Invert Selection and Previous Selection in the sketch editor (SolidWorks Help: Select, Invert Selection, Previous Selection).
const points = [{ name: 'O' }, { name: 'a' }, { name: 'b' }], edges = [{ name: 'l1' }, { name: 'c1' }];

test('select all takes every point and edge but not the origin', () => {
  const all = allKeys(points, edges);
  assert.deepEqual([...all].sort(), ['e:c1', 'e:l1', 'p:a', 'p:b']);
  assert.equal(allKeys([], []).size, 0);
});

test('invert flips what is selected and ignores keys that are not in the sketch', () => {
  const all = allKeys(points, edges);
  assert.deepEqual([...invertKeys(all, new Set(['e:l1', 'p:a']))].sort(), ['e:c1', 'p:b']);
  assert.deepEqual([...invertKeys(all, new Set(['e:gone']))].sort(), [...all].sort());
  assert.equal(invertKeys(all, all).size, 0);
  assert.equal(invertKeys(all, new Set()).size, all.size);
});

test('previous selection keeps the last non-empty selection that was left', () => {
  let memory = null;
  memory = rememberSelection(memory, new Set(), new Set(['e:l1']));
  assert.equal(memory, null, 'leaving an empty selection remembers nothing');
  memory = rememberSelection(memory, new Set(['e:l1']), new Set());
  assert.deepEqual([...memory], ['e:l1']);
  memory = rememberSelection(memory, new Set(), new Set(['p:a']));
  assert.deepEqual([...memory], ['e:l1'], 'an empty selection does not wipe the memory');
  memory = rememberSelection(memory, new Set(['p:a']), new Set(['p:a']));
  assert.deepEqual([...memory], ['e:l1'], 'the same selection is not a change');
  memory = rememberSelection(memory, new Set(['p:a', 'e:c1']), new Set(['e:c1']));
  assert.deepEqual([...memory].sort(), ['e:c1', 'p:a']);
});
