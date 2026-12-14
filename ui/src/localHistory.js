// Local history: a snapshot of each model's text, taken on its own when you open a file, save it, and after a pause in editing.
// It is kept in this browser, apart from Versions (which are the project's saved history) and from the recovery draft (which is
// only the latest unsaved text), so an edit made an hour ago and never saved can still be got back and compared.
// The store is IndexedDB; without it (tests, a private window that blocks it) the list is kept in memory for the session.

export const MAX_PER_FILE = 60;       // snapshots kept for one file
export const MAX_BYTES = 6_000_000;   // text kept for one file
export const IDLE_MS = 20_000;        // a pause in editing this long takes a snapshot

const DB = 'mt-local-history', STORE = 'files';
let memory = new Map(), dbPromise = null;

function open() {
  if (dbPromise) return dbPromise;
  dbPromise = new Promise(resolve => {
    try {
      if (typeof indexedDB === 'undefined') { resolve(null); return; }
      const request = indexedDB.open(DB, 1);
      request.onupgradeneeded = () => request.result.createObjectStore(STORE);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => resolve(null);
      request.onblocked = () => resolve(null);
    } catch { resolve(null); }
  });
  return dbPromise;
}

async function read(path) {
  const db = await open();
  if (!db) return memory.get(path) || [];
  return new Promise(resolve => {
    try {
      const request = db.transaction(STORE).objectStore(STORE).get(path);
      request.onsuccess = () => resolve(Array.isArray(request.result) ? request.result : []);
      request.onerror = () => resolve(memory.get(path) || []);
    } catch { resolve(memory.get(path) || []); }
  });
}

async function write(path, list) {
  memory.set(path, list);
  const db = await open();
  if (!db) return;
  await new Promise(resolve => {
    try {
      const tx = db.transaction(STORE, 'readwrite');
      tx.objectStore(STORE).put(list, path);
      tx.oncomplete = () => resolve(); tx.onerror = () => resolve(); tx.onabort = () => resolve();
    } catch { resolve(); }
  });
}

// A short hash of the text, to tell two snapshots apart without comparing them.
export function hashOf(text) {
  let h = 5381;
  for (let i = 0; i < text.length; i++) h = ((h << 5) + h + text.charCodeAt(i)) | 0;
  return `${text.length}:${(h >>> 0).toString(36)}`;
}

// Which snapshots to keep: never more than MAX_PER_FILE or MAX_BYTES; the oldest automatic ones go first, then the oldest saved ones.
// The newest snapshot and every one that was kept by hand (pinned) stay.
export function thin(list, { maxCount = MAX_PER_FILE, maxBytes = MAX_BYTES } = {}) {
  const kept = [...list];
  const size = () => kept.reduce((sum, row) => sum + row.text.length, 0);
  const drop = predicate => { for (let i = kept.length - 1; i >= 1; i--) { if (predicate(kept[i])) { kept.splice(i, 1); return true; } } return false; };   // the list is newest first
  while (kept.length > maxCount || size() > maxBytes) {
    if (kept.length <= 1) break;
    if (drop(row => !row.pinned && row.reason === 'edited')) continue;
    if (drop(row => !row.pinned && row.reason === 'opened')) continue;
    if (drop(row => !row.pinned)) continue;
    break;
  }
  return kept;
}

// reason: 'opened' | 'saved' | 'edited' | 'restored' | 'kept'. Returns the new snapshot, or null when the text is the same as the newest one.
export async function addSnapshot(path, text, reason = 'edited', now = Date.now()) {
  if (!path || typeof text !== 'string' || !text) return null;
  const list = await read(path), hash = hashOf(text);
  if (list[0]?.hash === hash) {
    if (reason === 'saved' && list[0].reason !== 'saved' && !list[0].pinned) { list[0] = { ...list[0], reason: 'saved', at: now }; await write(path, list); return list[0]; }   // the same text, now saved: the snapshot says so
    return null;
  }
  const row = { id: `${now.toString(36)}-${Math.random().toString(36).slice(2, 6)}`, at: now, reason, text, hash, lines: text.split('\n').length };
  const next = thin([row, ...list]);
  await write(path, next);
  return row;
}

export async function listSnapshots(path) { return path ? read(path) : []; }

export async function pinSnapshot(path, id, pinned = true) {
  const list = await read(path), next = list.map(row => row.id === id ? { ...row, pinned } : row);
  await write(path, next);
  return next;
}

export async function removeSnapshot(path, id) {
  const next = (await read(path)).filter(row => row.id !== id);
  await write(path, next);
  return next;
}

export async function clearSnapshots(path) { await write(path, []); }

// Tests only: forget the in-memory copy.
export function resetMemory() { memory = new Map(); }

// ---- compare

// The lines that differ between two texts, with the unchanged lines around them: [{ type: 'same' | 'add' | 'del', text, a, b }] (a, b: 1-based line numbers).
// Long unchanged runs are cut to `context` lines at each end with one { type: 'gap', count } row between.
const MAX_CELLS = 4_000_000;
export function diffOps(from, to, context = 2) {
  const a = from.split('\n'), b = to.split('\n');
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start++;
  let endA = a.length, endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) { endA--; endB--; }
  const ops = [];
  for (let i = 0; i < start; i++) ops.push({ type: 'same', text: a[i], a: i + 1, b: i + 1 });
  const midA = a.slice(start, endA), midB = b.slice(start, endB);
  if (midA.length * midB.length > MAX_CELLS) {
    midA.forEach((text, i) => ops.push({ type: 'del', text, a: start + i + 1 }));
    midB.forEach((text, i) => ops.push({ type: 'add', text, b: start + i + 1 }));
  } else {
    const width = midB.length + 1, table = new Uint32Array((midA.length + 1) * width);
    for (let i = midA.length - 1; i >= 0; i--) for (let j = midB.length - 1; j >= 0; j--) {
      table[i * width + j] = midA[i] === midB[j] ? table[(i + 1) * width + j + 1] + 1 : Math.max(table[(i + 1) * width + j], table[i * width + j + 1]);
    }
    let i = 0, j = 0;
    while (i < midA.length || j < midB.length) {
      if (i < midA.length && j < midB.length && midA[i] === midB[j]) { ops.push({ type: 'same', text: midA[i], a: start + i + 1, b: start + j + 1 }); i++; j++; }
      else if (j >= midB.length || (i < midA.length && table[(i + 1) * width + j] >= table[i * width + j + 1])) { ops.push({ type: 'del', text: midA[i], a: start + i + 1 }); i++; }
      else { ops.push({ type: 'add', text: midB[j], b: start + j + 1 }); j++; }
    }
  }
  for (let k = 0; endA + k < a.length; k++) ops.push({ type: 'same', text: a[endA + k], a: endA + k + 1, b: endB + k + 1 });
  if (!context && context !== 0) return ops;
  // keep only the changed lines and `context` lines around them
  const near = new Array(ops.length).fill(false);
  ops.forEach((op, at) => { if (op.type !== 'same') for (let k = Math.max(0, at - context); k <= Math.min(ops.length - 1, at + context); k++) near[k] = true; });
  const out = [];
  let skipped = 0;
  ops.forEach((op, at) => { if (near[at]) { if (skipped) { out.push({ type: 'gap', count: skipped }); skipped = 0; } out.push(op); } else skipped++; });
  if (skipped && out.length) out.push({ type: 'gap', count: skipped });
  return out;
}

export function summarise(from, to) {
  const ops = diffOps(from, to, null);
  const added = ops.filter(op => op.type === 'add').length, removed = ops.filter(op => op.type === 'del').length;
  return { added, removed, same: added === 0 && removed === 0 };
}

// "2 min ago", "yesterday 14:05" ...
export function ago(at, now = Date.now()) {
  const seconds = Math.max(0, Math.round((now - at) / 1000));
  if (seconds < 45) return 'just now';
  if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))} min ago`;
  const date = new Date(at), time = `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;
  const days = Math.floor((new Date(now).setHours(0, 0, 0, 0) - new Date(at).setHours(0, 0, 0, 0)) / 86400000);
  if (days <= 0) return `today ${time}`;
  if (days === 1) return `yesterday ${time}`;
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')} ${time}`;
}
