import assert from 'node:assert/strict';
import test from 'node:test';
import { describeFreshness, loadedBundle, runUpdate, watchFreshness, POLL_MS, MIN_GAP_MS } from './src/freshness.js';

const fake = src => ({ querySelector: () => (src === undefined ? null : { getAttribute: () => src }) });

test('the bundle this page started from is read from its script tag', () => {
  assert.equal(loadedBundle(fake('/assets/index-AbC123_x-9.js')), 'assets/index-AbC123_x-9.js');
  assert.equal(loadedBundle(fake('/assets/index-Next99.js?v=2')), 'assets/index-Next99.js');
  assert.equal(loadedBundle(fake('/src/main.jsx')), null);      // the dev server: no built bundle to compare
  assert.equal(loadedBundle(fake(undefined)), null);
  assert.equal(loadedBundle(null), null);
});

test('nothing is behind: no note', () => {
  assert.equal(describeFreshness({ server_stale: false, ui_bundle: 'assets/index-A.js', changed_files: [], changed_count: 0 }, 'assets/index-A.js'), null);
  assert.equal(describeFreshness(null, 'assets/index-A.js'), null);
  assert.equal(describeFreshness('text', 'x'), null);
  assert.equal(describeFreshness({}, null), null);
});

test('no way to tell which bundle was loaded (the dev server) never claims the interface is old', () => {
  assert.equal(describeFreshness({ server_stale: false, ui_bundle: 'assets/index-A.js' }, null), null);
  assert.equal(describeFreshness({ server_stale: false, ui_bundle: null }, 'assets/index-A.js'), null);
});

test('code changed on the server: restart, with the files named and the command offered', () => {
  const note = describeFreshness({ server_stale: true, changed_count: 2, changed_files: ['kernel/geometry_kernel.py', 'studio/studio_server.py'], ui_bundle: 'assets/index-A.js', update_command: 'powershell -File "x" -Port 3081' }, 'assets/index-A.js');
  assert.equal(note.label, 'Newer code is available: restart');
  assert.equal(note.server, true);
  assert.equal(note.ui, false);
  assert.match(note.detail, /2 code files have changed since this server started \(kernel\/geometry_kernel\.py, studio\/studio_server\.py\)\. Restart the Studio to use them\./);
  assert.equal(note.command, 'powershell -File "x" -Port 3081');
});

test('one file, and more files than are named', () => {
  assert.match(describeFreshness({ server_stale: true, changed_count: 1, changed_files: ['a.py'] }, null).detail, /^A code file has changed since this server started \(a\.py\)\. Restart the Studio to use it\./);
  assert.match(describeFreshness({ server_stale: true, changed_count: 20, changed_files: ['a.py', 'b.py'] }, null).detail, /20 code files have changed .*\(a\.py, b\.py and 18 more\)/);
});

test('only the interface rebuilt: reload, no command', () => {
  const note = describeFreshness({ server_stale: false, changed_count: 0, changed_files: [], ui_bundle: 'assets/index-NEW.js', update_command: 'powershell x' }, 'assets/index-OLD.js');
  assert.equal(note.label, 'New interface is available: reload');
  assert.equal(note.ui, true);
  assert.equal(note.server, false);
  assert.equal(note.command, '');
  assert.match(note.detail, /rebuilt since this page loaded\. Reload the page/);
});

test('both: restart first, and say to reload after it', () => {
  const note = describeFreshness({ server_stale: true, changed_count: 1, changed_files: ['a.py'], ui_bundle: 'assets/index-NEW.js' }, 'assets/index-OLD.js');
  assert.equal(note.label, 'Newer code is available: restart');
  assert.equal(note.ui, true);
  assert.match(note.detail, /Restart the Studio to use it\. The interface was rebuilt as well: reload this page after the restart\./);
});

// A fake window: timers run only when the test says so, listeners can be fired by hand.
function fakeEnv() {
  const timers = [], listeners = {}, docListeners = {};
  return {
    timers, fire: name => (listeners[name] || []).forEach(f => f()), fireDoc: name => (docListeners[name] || []).forEach(f => f()),
    setTimeout: (fn, ms) => { timers.push({ fn, ms }); return timers.length; }, clearTimeout: id => { if (timers[id - 1]) timers[id - 1].fn = null; },
    addEventListener: (n, f) => (listeners[n] ||= []).push(f), removeEventListener: (n, f) => { listeners[n] = (listeners[n] || []).filter(g => g !== f); },
    document: { visibilityState: 'visible', addEventListener: (n, f) => (docListeners[n] ||= []).push(f), removeEventListener: (n, f) => { docListeners[n] = (docListeners[n] || []).filter(g => g !== f); } },
  };
}
const settle = () => new Promise(resolve => setTimeout(resolve, 0));
const answering = body => { const calls = []; const fetcher = async url => { calls.push(url); return { ok: true, json: async () => body() }; }; return { calls, fetcher }; };

test('the watcher asks once at start and then only on its timer (the old hook asked on every render, ~200 a second)', async () => {
  const env = fakeEnv(), { calls, fetcher } = answering(() => ({ server_stale: false })), replies = [];
  const stop = watchFreshness(r => replies.push(r), { fetcher, env, now: () => 0 });
  await settle();
  assert.equal(calls.length, 1);
  assert.equal(replies.length, 1);
  assert.equal(env.timers.length, 1);
  assert.equal(env.timers[0].ms, POLL_MS);
  env.timers[0].fn(); await settle();                // the next poll: same answer, so no new state (no re-render)
  assert.equal(calls.length, 2);
  assert.equal(replies.length, 1);
  stop();
  assert.equal(env.timers.at(-1).fn, null, 'stopping clears the timer');
});

test('focus asks again, but not within MIN_GAP_MS of the last question', async () => {
  const env = fakeEnv(), { calls, fetcher } = answering(() => ({})); let t = 0;
  const stop = watchFreshness(() => {}, { fetcher, env, now: () => t });
  await settle();
  env.fire('focus'); env.fireDoc('visibilitychange'); await settle();
  assert.equal(calls.length, 1);
  t = MIN_GAP_MS; env.fire('focus'); await settle();
  assert.equal(calls.length, 2);
  stop();
  t = 10 * MIN_GAP_MS; env.fire('focus'); await settle();
  assert.equal(calls.length, 2, 'no listener left after stop');
});

test('a changed answer is passed on; a hidden window does not ask', async () => {
  let stale = false; const env = fakeEnv(), { calls, fetcher } = answering(() => ({ server_stale: stale })), replies = [];
  watchFreshness(r => replies.push(r), { fetcher, env, now: () => 0 });
  await settle();
  stale = true; env.timers[0].fn(); await settle();
  assert.deepEqual(replies.map(r => r.server_stale), [false, true]);
  env.document.visibilityState = 'hidden'; env.timers[1].fn(); await settle();
  assert.equal(calls.length, 2);
});

test('a dismissed note comes back only when what is behind changes', () => {
  const a = describeFreshness({ server_stale: true, changed_count: 1, changed_files: ['a.py'] }, null).signature;
  assert.equal(describeFreshness({ server_stale: true, changed_count: 1, changed_files: ['a.py'] }, null).signature, a);
  assert.notEqual(describeFreshness({ server_stale: true, changed_count: 2, changed_files: ['a.py', 'b.py'] }, null).signature, a);
  assert.notEqual(describeFreshness({ server_stale: true, changed_count: 1, changed_files: ['c.py'] }, null).signature, a);
  assert.notEqual(describeFreshness({ server_stale: false, ui_bundle: 'assets/index-N.js' }, 'assets/index-O.js').signature, a);
});

test('update and restart: waits for the server to go down and come back, then says so', async () => {
  const seen = []; let asks = 0;
  const fetcher = async (url, options) => {
    seen.push(url);
    if (url === '/api/studio/update') { assert.equal(options.method, 'POST'); assert.equal(options.headers['X-MT-Transport'], 'shared-workspace-v1'); return { ok: true, json: async () => ({ started: true }) }; }
    asks += 1;
    if (asks === 1) return { ok: true };            // still the old server
    if (asks <= 3) throw new Error('down');
    return { ok: true };                              // the new one
  };
  const result = await runUpdate({ fetcher, sleep: async () => {}, now: () => 0 });
  assert.equal(result.status, 'restarted');
});

test('update and restart: a refusal, a server that never went down, and one that never came back', async () => {
  const refuse = async () => ({ ok: false, json: async () => ({ error: 'Only from this machine' }) });
  assert.deepEqual(await runUpdate({ fetcher: refuse, sleep: async () => {} }), { status: 'refused', message: 'Only from this machine' });
  let clock = 0; const tick = async () => { clock += 20_000; };
  const stays = async url => (url === '/api/studio/update' ? { ok: true } : { ok: true });
  const answer = await runUpdate({ fetcher: async url => (url === '/api/studio/update-log' ? { ok: true, json: async () => ({ log: 'STOPPED: it has diverged' }) } : { ok: true }), sleep: tick, now: () => clock });
  assert.deepEqual(answer, { status: 'unchanged', log: 'STOPPED: it has diverged' });          // the window can say why
  clock = 0;
  assert.equal((await runUpdate({ fetcher: stays, sleep: tick, now: () => clock })).status, 'unchanged');
  clock = 0;
  const gone = async url => { if (url === '/api/studio/update') return { ok: true }; throw new Error('down'); };
  assert.equal((await runUpdate({ fetcher: gone, sleep: tick, now: () => clock })).status, 'timeout');
});

test('update and restart: an agent that is working is named, and the second press says to go on', async () => {
  const sent = [];
  const fetcher = async (url, options) => { sent.push(JSON.parse(options.body)); return { ok: true, json: async () => ({ started: false, working: 'An agent run is working: "Make a bracket".' }) }; };
  assert.deepEqual(await runUpdate({ fetcher, sleep: async () => {} }), { status: 'working', message: 'An agent run is working: "Make a bracket".' });
  await runUpdate({ fetcher, force: true, sleep: async () => {} });
  assert.deepEqual(sent, [{}, { force: true }]);
});
