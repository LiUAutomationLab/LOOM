import assert from 'node:assert/strict';
import test from 'node:test';
import { stackEntries, entryText, stepIndex } from './src/selectOther.js';

test('Tab and the wheel step through the list and wrap round', () => {
  assert.equal(stepIndex(0, -1, 1), -1);
  assert.equal(stepIndex(4, -1, 1), 0, 'the first Tab lands on the first row');
  assert.equal(stepIndex(4, -1, -1), 3, 'the first Shift+Tab on the last');
  assert.equal(stepIndex(4, 0, 1), 1);
  assert.equal(stepIndex(4, 3, 1), 0, 'past the end wraps to the top');
  assert.equal(stepIndex(4, 0, -1), 3, 'before the top wraps to the end');
  assert.equal(stepIndex(1, 0, 1), 0);
});

test('the list is nearest first, one row per thing', () => {
  const rows = stackEntries([
    { kind: 'body', key: 'b2', label: 'Rear', distance: 0.5 },
    { kind: 'face', key: 'f1', label: 'Front', distance: 0.2 },
    { kind: 'face', key: 'f1', label: 'Front', distance: 0.3 },
    { kind: 'body', key: 'b1', label: 'Front', distance: 0.2 },
    { kind: 'edge', key: 'e1', distance: 0.2 },
    { kind: 'face', key: 'f2', label: 'Rear', distance: 0.5, hidden: true }
  ]);
  assert.deepEqual(rows.map(row => row.key), ['e1', 'f1', 'b1', 'f2', 'b2']);
  assert.equal(rows.find(row => row.key === 'f1').distance, 0.2);
});

test('the list is capped and skips rows without a key', () => {
  const many = Array.from({ length: 30 }, (_, i) => ({ kind: 'face', key: `f${i}`, distance: i }));
  assert.equal(stackEntries(many).length, 14);
  assert.equal(stackEntries([{ kind: 'face', distance: 1 }, null]).length, 0);
});

test('the words', () => {
  assert.equal(entryText({ kind: 'face', label: 'Bracket', hidden: true }), 'Face · Bracket (behind)');
  assert.equal(entryText({ kind: 'vertex' }), 'Corner');
});
