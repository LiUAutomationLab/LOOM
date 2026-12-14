import assert from 'node:assert/strict';
import test from 'node:test';
import { pruneSelection, rangeBetween } from './src/browserSelection.js';

test('a deleted feature leaves the selection; a renamed one is followed', () => {
  const picked = new Set(['a', 'b', 'c']);
  const gone = pruneSelection({ selected: 'b', picked }, ['a', 'c']);
  assert.equal(gone.selected, '');
  assert.deepEqual([...gone.picked], ['a', 'c']);
  const renamed = pruneSelection({ selected: 'b', picked }, ['a', 'b2', 'c'], { b: 'b2' });
  assert.equal(renamed.selected, 'b2');
  assert.deepEqual([...renamed.picked], ['a', 'b2', 'c']);
  const same = pruneSelection({ selected: 'a', picked }, ['a', 'b', 'c', 'd']);
  assert.equal(same.picked, picked, 'nothing changed: the same Set, so no re-render');
  assert.equal(same.selected, 'a');
  assert.equal(pruneSelection({ selected: '', picked: new Set() }, []).selected, '');
});

test('a range runs over the rows that are drawn, not over hidden ones', () => {
  const visible = ['b1', 'b2', 'u2'];   // u1 is hidden by a filter or a closed folder
  assert.deepEqual(rangeBetween(visible, 'b1', 'u2'), ['b1', 'b2', 'u2']);
  assert.deepEqual(rangeBetween(visible, 'u2', 'b1'), ['b1', 'b2', 'u2'], 'either direction');
  assert.deepEqual(rangeBetween(visible, 'zz', 'b2'), ['b2'], 'the first end is not drawn: only the clicked row');
  assert.deepEqual(rangeBetween(visible, 'b1', 'zz'), []);
});
