import test from 'node:test';
import assert from 'node:assert/strict';
import { clearDraft, listDrafts, readDraft, saveDraft, setDraftMirror, takeDiskDrafts } from './src/workspaceMemory.js';
import { bringBack, startDraftMirror } from './src/unfinishedWork.js';

const store = () => { const map = new Map(); return { getItem: key => map.get(key) ?? null, setItem: (key, value) => map.set(key, String(value)), removeItem: key => map.delete(key), key: i => [...map.keys()][i] ?? null, get length() { return map.size; } }; };

test('every draft is kept on disk too, in order, and goes when it is saved', async () => {
  const sent = [], storage = store();
  startDraftMirror(async body => { sent.push(body); });
  saveDraft('P/a.mt', 'one', 'saved', storage, 1); saveDraft('P/a.mt', 'two', 'saved', storage, 2); clearDraft('P/a.mt', storage);
  clearDraft('P/never.mt', storage);      // nothing was kept of it: nothing is sent
  await new Promise(resolve => setTimeout(resolve, 5));
  setDraftMirror(null);
  assert.deepEqual(sent.map(row => [row.source_path, row.source]), [['P/a.mt', 'one'], ['P/a.mt', 'two'], ['P/a.mt', null]]);
});

test('a draft too long for the browser is still kept on disk', async () => {
  const sent = [];
  startDraftMirror(async body => { sent.push(body); });
  assert.equal(saveDraft('P/big.mt', 'x'.repeat(1_000_001), 'saved', store(), 1), false);
  await new Promise(resolve => setTimeout(resolve, 5));
  setDraftMirror(null);
  assert.equal(sent.length, 1);
});

test('a browser takes in the drafts it lacks, keeps its own, and lets go of one saved elsewhere', () => {
  const storage = store();
  saveDraft('P/own.mt', 'mine', 'saved', storage, 9);
  takeDiskDrafts([{ path: 'P/own.mt', source: 'disk', savedAt: 20 }, { path: 'P/lost.mt', source: 'kept', savedAt: 3 }], storage);
  assert.equal(readDraft('P/own.mt', storage).source, 'mine');
  assert.equal(readDraft('P/lost.mt', storage).source, 'kept');
  takeDiskDrafts([], storage);
  assert.deepEqual(listDrafts(storage).map(row => row.path), ['P/own.mt']);
});

test('bringing agent work back keeps its changes as unsaved drafts', async () => {
  const kept = [];
  const found = await bringBack('abc', async () => ({ drafts: [{ path: 'P/part.mt', source: 'a' }, { path: 'P/home.mt', source: 'b' }], open: 'P/home.mt' }), (...row) => kept.push(row));
  assert.equal(found.open, 'P/home.mt');
  assert.deepEqual(kept, [['P/part.mt', 'a', null], ['P/home.mt', 'b', null]]);
});
