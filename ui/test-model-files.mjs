// Pack and go, Copy design and Used in (gap audit AS-161 to AS-163): the words and the ticks.
import test from 'node:test';
import assert from 'node:assert/strict';
import { copyRows, copySet, packSummary, usedInText } from './src/p6/modelFiles.js';

const found = { source_path: 'User Library/A/Main.mt', standard: 5, files: [
  { path: 'User Library/A/Main.mt', kind: 'assembly', bytes: 2048, read_by: [] }, { path: 'User Library/A/Sub.mt', kind: 'assembly', bytes: 1024, read_by: ['User Library/A/Main.mt'] },
  { path: 'User Library/B/Pin.mt', kind: 'part', bytes: 1024, read_by: ['User Library/A/Sub.mt'] }, { path: 'materials.json', kind: 'rules and materials', bytes: 0, read_by: [] }] };

test('the summary says what stays out', () => {
  assert.equal(packSummary(found), '4 files, 4 KB. 5 classes come with the app and stay out.');
  assert.equal(packSummary(found, true), '4 files, 4 KB. And 5 classes of the app.');
});
test('a ticked part takes the sub-assembly that holds it along', () => {
  const rows = copyRows(found);
  assert.deepEqual(rows.map(row => row.path), ['User Library/A/Sub.mt', 'User Library/B/Pin.mt']);
  const set = copySet(rows, new Set(['User Library/B/Pin.mt']));
  assert.deepEqual([set.all.size, set.held], [2, ['User Library/A/Sub.mt']]);
  assert.equal(copySet(rows, new Set()).all.size, 0);
});
test('used in, in words', () => {
  assert.equal(usedInText({ used_in: [], through: [] }, 'Pin'), 'Pin is used in no other file.');
  assert.equal(usedInText({ used_in: [1, 2], through: [3] }, 'Pin'), 'Pin is used in 2 files, and through them in 1 more.');
});
