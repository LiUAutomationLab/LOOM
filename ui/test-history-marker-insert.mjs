// Every way of adding a feature follows the History marker (ui/src/historyMarker.js). Run: node test-history-marker-insert.mjs
import test from 'node:test';
import assert from 'node:assert/strict';

const events = [];
globalThis.window = { dispatchEvent: event => events.push(event.detail) };
globalThis.CustomEvent = class { constructor(type, init) { this.type = type; this.detail = init?.detail; } };
const { followMarker, historyMarker, markerAnchor, runAtMarker, setHistoryMarker } = await import('./src/historyMarker.js');

const PATH = 'User Library/Demo/Demo.mt';
const modules = names => names.map(name => ({ name }));
const fake = (names, results = {}) => {
  const calls = [];
  return { path: PATH, modules: modules(names), calls, run: async (command, params) => { calls.push({ command, params }); return command in results ? results[command] : { name: 'sketch3d2' }; } };
};
const reset = () => { setHistoryMarker(PATH, null); events.length = 0; };

test('the anchor is the marker feature, and only while it is still a module of the file', () => {
  reset();
  assert.equal(markerAnchor(PATH, modules(['a', 'b'])), null);           // no marker: the end
  setHistoryMarker(PATH, 'a');
  assert.equal(markerAnchor(PATH, modules(['a', 'b'])), 'a');
  assert.equal(markerAnchor(PATH, modules(['b'])), null);                // the marked feature was deleted
  assert.equal(markerAnchor(PATH, undefined), null);
  assert.equal(markerAnchor('other.mt', modules(['a'])), null);          // one marker per file
});

test('an insert with the marker on an earlier feature goes in after it and the marker moves onto the new feature', async () => {
  reset(); setHistoryMarker(PATH, 'base');
  const tools = fake(['base', 'post', 'round']);
  const result = await runAtMarker(tools, 'sketch3d.commit', { entities: ['point a 0 0 0'] });
  assert.deepEqual(tools.calls, [{ command: 'sketch3d.commit', params: { entities: ['point a 0 0 0'], after: 'base' } }]);
  assert.equal(result.name, 'sketch3d2');
  assert.equal(historyMarker(PATH), 'sketch3d2');
});

test('with no marker nothing is added to the command and no marker appears', async () => {
  reset();
  const tools = fake(['base', 'post']);
  await runAtMarker(tools, 'sketch.commit', { plane: {}, entities: [] });
  assert.deepEqual(tools.calls[0].params, { plane: {}, entities: [] });
  assert.equal(historyMarker(PATH), null);
});

test('a marker on a feature that was deleted is ignored, not sent as after', async () => {
  reset(); setHistoryMarker(PATH, 'gone');
  const tools = fake(['base']);
  await runAtMarker(tools, 'module.insert', { class: 'X' });
  assert.equal('after' in tools.calls[0].params, false);
  assert.equal(historyMarker(PATH), 'gone');
});

test('an explicit after (Paste on a module) wins, and the marker follows only when it was on that module', async () => {
  reset(); setHistoryMarker(PATH, 'base');
  let tools = fake(['base', 'post'], { 'module.insert': { name: 'copy1' } });
  await runAtMarker(tools, 'module.insert', { class: 'X', after: 'post' });
  assert.equal(tools.calls[0].params.after, 'post');
  assert.equal(historyMarker(PATH), 'base');                              // pasted after another feature: the marker stays
  await runAtMarker(tools, 'module.insert', { class: 'X', after: 'base' });
  assert.equal(historyMarker(PATH), 'copy1');
});

test('a command that says no name, a stale reply or a failure leaves the marker where it was', async () => {
  reset(); setHistoryMarker(PATH, 'base');
  const stale = fake(['base'], { 'module.insert': null });
  assert.equal(await runAtMarker(stale, 'module.insert', {}), null);
  assert.equal(historyMarker(PATH), 'base');
  const nameless = fake(['base'], { 'module.insert': {} });
  await runAtMarker(nameless, 'module.insert', {});
  assert.equal(historyMarker(PATH), 'base');
  const failing = { path: PATH, modules: modules(['base']), run: async () => { throw new Error('refused'); } };
  await assert.rejects(runAtMarker(failing, 'module.insert', {}), /refused/);
  assert.equal(historyMarker(PATH), 'base');
});

test('followMarker alone: the Ribbon panel passes the module it went after', () => {
  reset(); setHistoryMarker(PATH, 'base');
  followMarker(PATH, 'post', 'x1');                                       // went after a feature that is not the marker
  assert.equal(historyMarker(PATH), 'base');
  followMarker(PATH, 'base', '');                                         // no name
  assert.equal(historyMarker(PATH), 'base');
  followMarker(PATH, null, 'x1');                                         // went to the end
  assert.equal(historyMarker(PATH), 'base');
  followMarker(PATH, 'base', 'x1');
  assert.equal(historyMarker(PATH), 'x1');
});

test('hostile: a tools object with no modules or path still runs the command', async () => {
  reset();
  const calls = [];
  const result = await runAtMarker({ run: async (command, params) => { calls.push([command, params]); return { name: 'n' }; } }, 'module.insert', { class: 'X' });
  assert.equal(result.name, 'n');
  assert.deepEqual(calls, [['module.insert', { class: 'X' }]]);
});
