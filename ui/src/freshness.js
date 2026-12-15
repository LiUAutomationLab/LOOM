import { useEffect, useState } from 'react';

// "Newer code is available": a Studio never updates itself, so the status bar says when the server's code, or the interface build, has moved on
// from what this window runs. The server side is studio_freshness.py; /api/freshness says which. Nothing here restarts anything.

export const POLL_MS = 30_000;

// The interface bundle this page was started from: assets/index-<hash>.js. A rebuild gives the next one a new name.
export function loadedBundle(doc = globalThis.document) {
  const script = doc?.querySelector?.('script[type="module"][src*="/assets/index-"]');
  const match = script && /assets\/index-[\w-]+\.js/.exec(script.getAttribute('src') || '');
  return match ? match[0] : null;
}

// What the status bar should say, or null when nothing is behind. `reply` is /api/freshness; `loaded` the bundle this page started from.
export function describeFreshness(reply, loaded) {
  if (!reply || typeof reply !== 'object') return null;
  const server = Boolean(reply.server_stale);
  const ui = Boolean(reply.ui_bundle && loaded && reply.ui_bundle !== loaded);
  if (!server && !ui) return null;
  const files = Array.isArray(reply.changed_files) ? reply.changed_files : [];
  const count = Number(reply.changed_count) || files.length, more = Math.max(0, count - files.length);
  const names = files.length ? ` (${files.join(', ')}${more ? ` and ${more} more` : ''})` : '';
  const detail = server
    ? `${count === 1 ? 'A code file has' : `${count} code files have`} changed since this server started${names}. Restart the Studio to use ${count === 1 ? 'it' : 'them'}.${ui ? ' The interface was rebuilt as well: reload this page after the restart.' : ''}`
    : 'The interface was rebuilt since this page loaded. Reload the page to use it.';
  return {
    server, ui,
    label: server ? 'Newer code is available: restart' : 'New interface is available: reload',
    detail,
    command: server && typeof reply.update_command === 'string' ? reply.update_command : '',
    signature: [server, files.join('|'), count, ui ? reply.ui_bundle : ''].join('/'),      // a dismissed note comes back when this changes
  };
}

// One stable fetcher. The hook used to take `fetcher = globalThis.fetch?.bind(globalThis)` as a default parameter, which made a new function
// on every render; as an effect dependency that re-ran the effect (and its immediate check) on every render, and each answer set new state,
// which rendered again: an endless loop of ~200 requests a second that ran the machine out of ports after ~20 minutes.
const defaultFetcher = (...args) => globalThis.fetch(...args);

// Asks now, every POLL_MS while visible, and when the window becomes visible or focused again (no more often than MIN_GAP_MS).
// `onReply` hears only answers that differ from the last one. Returns a stop function. Kept apart from React so it can be tested.
export const MIN_GAP_MS = 5_000;
export function watchFreshness(onReply, { fetcher = defaultFetcher, env = globalThis, now = () => Date.now() } = {}) {
  let stopped = false, timer = 0, last = '', lastAsked = -Infinity;
  const check = async () => {
    lastAsked = now();
    try {
      const response = await fetcher('/api/freshness?page=1', { cache: 'no-store' });   // page=1: a Studio page is open here (the launcher opens no second tab)
      if (!response.ok || stopped) return;
      const reply = await response.json(), text = JSON.stringify(reply);
      if (!stopped && text !== last) { last = text; onReply(reply); }
    } catch { /* restarting or away: keep what is known */ }
  };
  const visible = () => env.document?.visibilityState !== 'hidden';
  const tick = () => { if (visible()) check(); timer = env.setTimeout(tick, POLL_MS); };
  const wake = () => { if (visible() && now() - lastAsked >= MIN_GAP_MS) check(); };
  tick();
  env.document?.addEventListener?.('visibilitychange', wake);
  env.addEventListener?.('focus', wake);
  return () => { stopped = true; env.clearTimeout(timer); env.document?.removeEventListener?.('visibilitychange', wake); env.removeEventListener?.('focus', wake); };
}

export function useFreshness(fetcher = defaultFetcher) {
  const [reply, setReply] = useState(null);
  useEffect(() => watchFreshness(setReply, { fetcher }), [fetcher]);
  return reply;
}

// "Update and restart": asks the server to run the update (studio.ps1 / studio.sh update; it stops and starts the server itself), then waits for the server to go down
// and come back, and says what happened: 'restarted' (reload the page), 'unchanged' (it never went down: the script stopped, see the log),
// 'timeout' (it went down and did not return), or 'refused' (with the server's words in `message`).
// The end of the update's report, to show why nothing restarted ('' when it cannot be read).
async function updateLog(fetcher) {
  try { const reply = await fetcher('/api/studio/update-log', { cache: 'no-store' }); return reply.ok ? (await reply.json()).log || '' : ''; } catch { return ''; }
}

export async function runUpdate({ force = false, fetcher = defaultFetcher, sleep = ms => new Promise(done => setTimeout(done, ms)), now = () => Date.now(), pollMs = 2000, noRestartMs = 60_000, giveUpMs = 300_000 } = {}) {
  let response;
  try {
    response = await fetcher('/api/studio/update', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-MT-Transport': 'shared-workspace-v1' }, body: JSON.stringify(force ? { force: true } : {}) });
  } catch { return { status: 'refused', message: 'The Studio did not answer.' }; }
  if (!response.ok) {
    let message = 'The Studio refused to update.';
    try { message = (await response.json()).error || message; } catch { /* keep the default */ }
    return { status: 'refused', message };
  }
  let reply = null;
  try { reply = await response.json(); } catch { /* an older server: it started */ }
  if (reply?.started === false) return { status: 'working', message: reply.working || 'An agent is working in this Studio.' };   // it would be stopped with the Studio
  const began = now();
  let down = false;
  for (;;) {
    await sleep(pollMs);
    let up = false;
    try { up = (await fetcher('/api/freshness', { cache: 'no-store' })).ok; } catch { up = false; }
    if (!up) down = true;
    else if (down) return { status: 'restarted' };
    const waited = now() - began;
    if (!down && waited >= noRestartMs) return { status: 'unchanged', log: await updateLog(fetcher) };
    if (waited >= giveUpMs) return { status: 'timeout' };
  }
}
