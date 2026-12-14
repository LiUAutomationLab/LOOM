import assert from 'node:assert/strict';
import test from 'node:test';
import { lineChanges } from './src/lineDiff.js';

const sets = result => ({ added: [...result.added].sort((x, y) => x - y), modified: [...result.modified].sort((x, y) => x - y), removed: [...result.removed].sort((x, y) => x - y) });

test('identical text has no changes', () => {
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'a\nb\nc')), { added: [], modified: [], removed: [] });
});

test('an inserted line is added, an edited line is modified', () => {
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'a\nb\nnew\nc')), { added: [2], modified: [], removed: [] });
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'a\nB\nc')), { added: [], modified: [1], removed: [] });
});

test('a deleted line leaves a marker after the line above it', () => {
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'a\nc')), { added: [], modified: [], removed: [0] });
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'b\nc')), { added: [], modified: [], removed: [-1] });
});

test('one line replaced by three is one modified and two added', () => {
  assert.deepEqual(sets(lineChanges('a\nb\nc', 'a\nx\ny\nz\nc')), { added: [2, 3], modified: [1], removed: [] });
});

test('separate edits are separate hunks and the rest stays clean', () => {
  const base = Array.from({ length: 30 }, (_, i) => `line ${i}`).join('\n');
  const edited = base.replace('line 4', 'changed 4').replace('line 20\n', '');
  const found = sets(lineChanges(base, edited));
  assert.deepEqual(found.modified, [4]);
  assert.deepEqual(found.removed, [19]);
  assert.deepEqual(found.added, []);
});

test('appending and clearing', () => {
  assert.deepEqual(sets(lineChanges('a', 'a\nb\nc')), { added: [1, 2], modified: [], removed: [] });
  assert.deepEqual(sets(lineChanges('a\nb', '')), { added: [], modified: [0], removed: [0] });
});
