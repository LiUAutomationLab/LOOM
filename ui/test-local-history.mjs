import assert from 'node:assert/strict';
import test from 'node:test';
import { addSnapshot, ago, clearSnapshots, diffOps, hashOf, listSnapshots, pinSnapshot, removeSnapshot, resetMemory, summarise, thin } from './src/localHistory.js';

test.beforeEach(() => resetMemory());

test('the first text is a snapshot, the same text again is not', async () => {
  const first = await addSnapshot('p/A.mt', 'MT A {}', 'opened', 1000);
  assert.equal(first.reason, 'opened');
  assert.equal(await addSnapshot('p/A.mt', 'MT A {}', 'edited', 2000), null);
  assert.equal((await listSnapshots('p/A.mt')).length, 1);
});

test('saving the text that is already the newest snapshot marks it saved', async () => {
  await addSnapshot('p/A.mt', 'one', 'edited', 1000);
  const row = await addSnapshot('p/A.mt', 'one', 'saved', 5000);
  assert.equal(row.reason, 'saved');
  assert.equal(row.at, 5000);
  assert.equal((await listSnapshots('p/A.mt')).length, 1);
});

test('newest first, and files are kept apart', async () => {
  await addSnapshot('p/A.mt', 'a1', 'opened', 1000); await addSnapshot('p/A.mt', 'a2', 'edited', 2000); await addSnapshot('p/B.mt', 'b1', 'opened', 1500);
  assert.deepEqual((await listSnapshots('p/A.mt')).map(row => row.text), ['a2', 'a1']);
  assert.deepEqual((await listSnapshots('p/B.mt')).map(row => row.text), ['b1']);
});

test('thinning drops automatic snapshots before saved ones and keeps the newest and the pinned', () => {
  const row = (n, reason, extra = {}) => ({ id: String(n), at: n, reason, text: 'x'.repeat(10), hash: String(n), ...extra });
  const list = [row(6, 'edited'), row(5, 'saved'), row(4, 'edited'), row(3, 'edited', { pinned: true }), row(2, 'saved'), row(1, 'edited')];
  const kept = thin(list, { maxCount: 4 });
  assert.deepEqual(kept.map(r => r.id), ['6', '5', '3', '2']);
  const huge = thin([row(3, 'edited'), row(2, 'saved'), row(1, 'saved')], { maxBytes: 15 });
  assert.deepEqual(huge.map(r => r.id), ['3']);
});

test('pin, remove and clear', async () => {
  const a = await addSnapshot('p/A.mt', 'a1', 'edited', 1000); await addSnapshot('p/A.mt', 'a2', 'edited', 2000);
  assert.equal((await pinSnapshot('p/A.mt', a.id)).find(row => row.id === a.id).pinned, true);
  assert.equal((await removeSnapshot('p/A.mt', a.id)).length, 1);
  await clearSnapshots('p/A.mt');
  assert.equal((await listSnapshots('p/A.mt')).length, 0);
});

test('diffOps shows only changed lines with context, and a gap marker for the rest', () => {
  const from = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h'].join('\n'), to = ['a', 'b', 'c', 'd', 'e', 'f', 'G', 'h'].join('\n');
  const ops = diffOps(from, to, 1);
  assert.deepEqual(ops.map(op => op.type), ['gap', 'same', 'del', 'add', 'same']);
  assert.equal(ops[0].count, 5);
  assert.deepEqual(summarise(from, to), { added: 1, removed: 1, same: false });
  assert.equal(summarise('x', 'x').same, true);
  assert.deepEqual(summarise('a\nb', 'a\nb\nc\nd'), { added: 2, removed: 0, same: false });
});

test('ago words', () => {
  const now = new Date(2026, 10, 24, 15, 0, 0).getTime();
  assert.equal(ago(now - 10_000, now), 'just now');
  assert.equal(ago(now - 5 * 60_000, now), '5 min ago');
  assert.equal(ago(new Date(2026, 10, 24, 9, 5).getTime(), now), 'today 09:05');
  assert.equal(ago(new Date(2026, 10, 23, 23, 50).getTime(), now), 'yesterday 23:50');
  assert.match(ago(new Date(2026, 10, 1, 8, 0).getTime(), now), /^2026-11-01 08:00$/);
  assert.notEqual(hashOf('a'), hashOf('b'));
});
