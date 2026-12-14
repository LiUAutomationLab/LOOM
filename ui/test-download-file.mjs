import assert from 'node:assert/strict';
import test from 'node:test';
import { downloadFile, filenameFrom, savedMessage, sizeLabel } from './src/downloadFile.js';

const headers = (map = {}) => ({ get: key => map[key] ?? null });
const response = (ok, body, map = {}, status = ok ? 200 : 400) => ({ ok, status, headers: headers(map), text: async () => body, blob: async () => ({ size: body.length }) });
const run = async fetcher => { const log = { notes: [], fails: [], saved: [] }; const done = await downloadFile('/x', 'Table.step', { notify: m => log.notes.push(m), fail: m => log.fails.push(m), fetcher, save: (b, n) => log.saved.push(n) }); return { done, ...log }; };

test('the file name comes from the server, else the fallback', () => {
  assert.equal(filenameFrom('attachment; filename="Table.step"', 'x.step'), 'Table.step');
  assert.equal(filenameFrom("attachment; filename*=UTF-8''My%20Table.stl", 'x.stl'), 'My Table.stl');
  assert.equal(filenameFrom(null, 'x.step'), 'x.step');
});

test('sizes read as B, KB or MB', () => {
  assert.equal(sizeLabel(500), '500 B');
  assert.equal(sizeLabel(2048), '2 KB');
  assert.equal(sizeLabel(3 * 1024 * 1024), '3.0 MB');
  assert.equal(sizeLabel(NaN), '');
});

test('a partial export says what was skipped', () => {
  assert.equal(savedMessage('a.step', 2048, headers({ 'X-Export-Skipped': '2', 'X-Export-Warning': 'No solid in cup.' })), 'Saved a.step (2 KB). 2 parts were skipped. No solid in cup.');
  assert.equal(savedMessage('a.step', 10, headers({ 'X-Export-Skipped': '0' })), 'Saved a.step (10 B).');
});

test('success: prepares, saves under the server name, and says it is saved', async () => {
  const result = await run(async () => response(true, 'abcd', { 'Content-Disposition': 'attachment; filename="Table.step"' }));
  assert.equal(result.done, true);
  assert.deepEqual(result.saved, ['Table.step']);
  assert.equal(result.notes[0], 'Preparing Table.step…');
  assert.equal(result.notes[1], 'Saved Table.step (4 B).');
  assert.deepEqual(result.fails, []);
});

test('a refused export shows the server message and saves nothing', async () => {
  const result = await run(async () => response(false, JSON.stringify({ error: 'Model has no solid output' })));
  assert.equal(result.done, false);
  assert.deepEqual(result.saved, []);
  assert.deepEqual(result.fails, ['Could not export Table.step: Model has no solid output.']);
});

test('an unreachable server is reported too', async () => {
  const result = await run(async () => { throw new Error('Failed to fetch'); });
  assert.deepEqual(result.fails, ['Could not export Table.step: Failed to fetch.']);
});
