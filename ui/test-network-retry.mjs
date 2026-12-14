// Hands-on HP-06 (2026-12-08): a page opened while the server is still starting asks its reads again instead of staying broken.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { fetchRetrying } from './src/networkRetry.js';

const noSleep = () => Promise.resolve();

test('HP-06: a read waits for the server to come up', async () => {
  let calls = 0;
  const fetcher = async () => { calls += 1; if (calls < 3) throw new TypeError('Failed to fetch'); return { status: 200, ok: true }; };
  const response = await fetchRetrying('/api/library', {}, { fetcher, sleep: noSleep });
  assert.equal(response.status, 200);
  assert.equal(calls, 3);
});

test('HP-06: "not ready" answers are asked again too, other errors are not', async () => {
  let calls = 0;
  const ready = await fetchRetrying('/api/library', {}, { fetcher: async () => ({ status: ++calls < 2 ? 503 : 200 }), sleep: noSleep });
  assert.equal(ready.status, 200);
  calls = 0;
  const notFound = await fetchRetrying('/api/x', {}, { fetcher: async () => { calls += 1; return { status: 404 }; }, sleep: noSleep });
  assert.equal(notFound.status, 404);
  assert.equal(calls, 1);
});

test('HP-06: writes are sent once, and a server that never comes up still fails', async () => {
  let calls = 0;
  await assert.rejects(fetchRetrying('/api/library/save', { method: 'POST' }, { fetcher: async () => { calls += 1; throw new TypeError('Failed to fetch'); }, sleep: noSleep }));
  assert.equal(calls, 1);
  calls = 0;
  await assert.rejects(fetchRetrying('/api/library', {}, { fetcher: async () => { calls += 1; throw new TypeError('Failed to fetch'); }, sleep: noSleep, waitMs: 2000 }));
  assert.ok(calls > 1 && calls < 10, `asked ${calls} times within the wait`);
});

test('HP-06: every api() call goes through the retrying fetch', () => {
  const model = readFileSync(new URL('./src/model.js', import.meta.url), 'utf8');
  assert.match(model, /await fetchRetrying\(path,/);
  assert.doesNotMatch(model, /await fetch\(path,/);
});
