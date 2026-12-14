import assert from 'node:assert/strict';
import test from 'node:test';

// apiShared: the library list is asked for by the page and by the library tree at the same moment; it must go to the server once.
const store = new Map();
globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)), removeItem: key => store.delete(key) };
const { apiShared } = await import('./src/model.js');

const reply = body => ({ ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => body, text: async () => JSON.stringify(body), clone() { return this; }, body: null });
function serve(handler) { const calls = []; globalThis.fetch = async (path, options) => { calls.push(path); return handler(path, options, calls.length); }; return calls; }

test('two asks at the same moment are one request, and both get the answer', async () => {
  const calls = serve(async () => { await new Promise(resolve => setTimeout(resolve, 20)); return reply({ entries: [1, 2, 3] }); });
  const [a, b] = await Promise.all([apiShared('/api/library'), apiShared('/api/library')]);
  assert.equal(calls.length, 1);
  assert.deepEqual(a.entries, [1, 2, 3]);
  assert.equal(a, b, 'the same object: callers read it and do not change it');
});

test('an ask after the answer has come goes to the server again', async () => {
  const calls = serve(async (path, options, n) => reply({ n }));
  assert.equal((await apiShared('/api/library')).n, 1);
  assert.equal((await apiShared('/api/library')).n, 2);
  assert.equal(calls.length, 2);
});

test('different paths are not mixed up', async () => {
  const calls = serve(async path => reply({ path }));
  const [a, b] = await Promise.all([apiShared('/api/one'), apiShared('/api/two')]);
  assert.deepEqual([a.path, b.path], ['/api/one', '/api/two']);
  assert.equal(calls.length, 2);
});

test('a failed request fails both askers and does not stay stuck', async () => {
  serve(async () => ({ ok: false, status: 500, headers: { get: () => 'application/json' }, json: async () => ({ error: 'boom' }), text: async () => '{"error":"boom"}', clone() { return this; }, body: null }));
  const results = await Promise.allSettled([apiShared('/api/library'), apiShared('/api/library')]);
  assert.deepEqual(results.map(row => row.status), ['rejected', 'rejected']);
  const calls = serve(async () => reply({ ok: 1 }));
  assert.deepEqual(await apiShared('/api/library'), { ok: 1 });   // the failure was forgotten
  assert.equal(calls.length, 1);
});
