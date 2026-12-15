// Live run updates: one shared EventSource on GET /api/runs/events (mtstudio/studio/run_events.py) for every page that follows agent runs.
// Each event is small: { id, project, state, step, message, progress }. Pages read the run itself when an event says it changed.
//
// While the stream is open the pages slow their polling to a long fallback (pollInterval); when it cannot open (no EventSource, the server
// refused it, an old server without the route) they keep polling as before. A stream the browser gave up on is tried again after RETRY_MS.

export const RETRY_MS = 30000;
export const SLOW_POLL_MS = 30000;
export const DEBOUNCE_MS = 250;

const CLOSED = 2;   // EventSource.CLOSED
const defaultFactory = () => (typeof EventSource === 'function' ? new EventSource('/api/runs/events') : null);
let factory = defaultFactory;
let source = null, open = false, retry = null;
const listeners = new Set(), watchers = new Set();

function setOpen(next) {
  if (open === next) return;
  open = next;
  for (const watcher of [...watchers]) { try { watcher(open); } catch { /* one page's failure is not the others' */ } }
}

function drop() {
  if (!source) return;
  source.onopen = null; source.onerror = null;
  try { source.close(); } catch { /* already closed */ }
  source = null;
}

function connect() {
  if (source || retry || (!listeners.size && !watchers.size)) return;
  let next = null;
  try { next = factory(); } catch { next = null; }
  if (!next) return;   // no EventSource here: the pages poll as they always did
  source = next;
  next.onopen = () => setOpen(true);
  next.addEventListener('run', message => {
    let event;
    try { event = JSON.parse(message.data); } catch { return; }
    for (const listener of [...listeners]) { try { listener(event); } catch { /* as above */ } }
  });
  next.onerror = () => {   // the browser reconnects by itself (CONNECTING); when it gave up (CLOSED), try again later. Poll meanwhile.
    setOpen(false);
    if (next.readyState === CLOSED && source === next) {
      drop();
      retry = setTimeout(() => { retry = null; connect(); }, RETRY_MS);
    }
  };
}

function stopIfIdle() {
  if (listeners.size || watchers.size) return;
  clearTimeout(retry); retry = null;
  drop();
  setOpen(false);
}

/** Call fn(event) for every run event. Returns the unsubscribe function. */
export function subscribe(fn) {
  listeners.add(fn);
  connect();
  return () => { listeners.delete(fn); stopIfIdle(); };
}

/** Call fn(open) now and whenever the stream opens or fails. Returns the unsubscribe function. */
export function watchOpen(fn) {
  watchers.add(fn);
  try { fn(open); } catch { /* as above */ }
  connect();
  return () => { watchers.delete(fn); stopIfIdle(); };
}

export const isOpen = () => open;

/** The polling period to use now: the page's own while there is no stream, a long fallback while there is. */
export const pollInterval = (fast, slow = SLOW_POLL_MS) => (open ? slow : fast);

/** Call refresh() once, DEBOUNCE_MS after a burst of matching events, and when the stream (re)opens (events may have been missed). Returns stop. */
export function follow(refresh, { match = () => true, delay = DEBOUNCE_MS } = {}) {
  let timer = null, stopped = false;
  const soon = () => { if (stopped) return; clearTimeout(timer); timer = setTimeout(() => { timer = null; if (!stopped) refresh(); }, delay); };
  const unsubscribe = subscribe(event => { if (match(event)) soon(); });
  let seen = open;
  const unwatch = watchOpen(now => { if (now && !seen) soon(); seen = now; });
  return () => { stopped = true; clearTimeout(timer); unsubscribe(); unwatch(); };
}

/** Tests only: make the stream with another factory (and start afresh). */
export function setEventSourceFactory(make) {
  clearTimeout(retry); retry = null;
  drop();
  setOpen(false);
  factory = make || defaultFactory;
}
