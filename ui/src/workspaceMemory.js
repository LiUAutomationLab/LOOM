// Per-browser memory for the start screen: recent files, unsaved-draft recovery
// and cached 3D thumbnails. The .mt files stay the durable model; everything here is
// a convenience that may be missing (private window, cleared storage) and the app
// must work without it, so every read and write is guarded.
const RECENT_KEY = 'mt-studio.recent.v1';
const DRAFT_PREFIX = 'mt-studio.draft.v1:';
const THUMB_PREFIX = 'mt-studio.thumb.v1:';
export const MAX_RECENT = 8;
export const MAX_DRAFT_CHARS = 1_000_000;
// An empty 320px frame compresses to ~1.5 KB; a real model is several times that.
export const MIN_THUMBNAIL_CHARS = 3000;

const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };
const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };

export function readRecent(storage = defaultStorage()) {
  return guard(() => {
    const rows = JSON.parse(storage.getItem(RECENT_KEY) || '[]');
    return Array.isArray(rows) ? rows.filter(row => typeof row?.path === 'string') : [];
  }, []);
}

export function rememberRecent(path, storage = defaultStorage(), now = Date.now()) {
  if (!path) return readRecent(storage);
  const rows = [{ path, openedAt: now }, ...readRecent(storage).filter(row => row.path !== path)].slice(0, MAX_RECENT);
  guard(() => storage.setItem(RECENT_KEY, JSON.stringify(rows)));
  return rows;
}

export function forgetRecent(path, storage = defaultStorage()) {
  const rows = readRecent(storage).filter(row => row.path !== path);
  guard(() => storage.setItem(RECENT_KEY, JSON.stringify(rows)));
  return rows;
}

// A second copy of every draft on disk (unfinishedWork.js sets where): a browser that loses its storage does not lose the work.
let mirror = null;
const mirrored = new Set();
export function setDraftMirror(send) { mirror = send; }

// A draft is only worth recovering when it differs from what is on disk.
export function saveDraft(path, source, savedSource, storage = defaultStorage(), now = Date.now()) {
  if (!path || typeof source !== 'string') return false;
  if (source === savedSource) { clearDraft(path, storage); return false; }
  if (mirror) { mirrored.add(path); mirror(path, source, now); }
  if (source.length > MAX_DRAFT_CHARS) return false;
  return guard(() => { storage.setItem(DRAFT_PREFIX + path, JSON.stringify({ path, source, savedAt: now })); return true; }, false);
}

export function readDraft(path, storage = defaultStorage()) {
  return guard(() => {
    const row = JSON.parse(storage.getItem(DRAFT_PREFIX + path) || 'null');
    return row && typeof row.source === 'string' ? row : null;
  }, null);
}

export function clearDraft(path, storage = defaultStorage()) {
  if (mirror && (mirrored.delete(path) || readDraft(path, storage))) mirror(path, null);
  guard(() => storage.removeItem(DRAFT_PREFIX + path));
}

// The copies on disk that this browser does not have come in marked `disk`; a marked one that is gone from the disk was saved elsewhere, and goes.
export function takeDiskDrafts(rows, storage = defaultStorage()) {
  const there = new Set(rows.map(row => row.path));
  let changed = false;
  for (const { path } of listDrafts(storage)) if (readDraft(path, storage)?.disk && !there.has(path)) { guard(() => storage.removeItem(DRAFT_PREFIX + path)); changed = true; }
  for (const { path, source, savedAt } of rows) {
    const own = readDraft(path, storage);
    if (own && (!own.disk || own.savedAt >= savedAt)) continue;
    guard(() => { storage.setItem(DRAFT_PREFIX + path, JSON.stringify({ path, source, savedAt, disk: true })); changed = true; });
  }
  return changed;
}

export function listDrafts(storage = defaultStorage()) {
  return guard(() => {
    const rows = [];
    for (let i = 0; i < storage.length; i++) {
      const key = storage.key(i);
      if (key?.startsWith(DRAFT_PREFIX)) {
        const row = readDraft(key.slice(DRAFT_PREFIX.length), storage);
        if (row) rows.push({ path: row.path, savedAt: row.savedAt, characters: row.source.length });
      }
    }
    return rows.sort((a, b) => b.savedAt - a.savedAt);
  }, []);
}

export function saveThumbnail(path, dataUrl, storage = defaultStorage()) {
  if (!path || !/^data:image\/(png|jpeg|webp);base64,/.test(dataUrl || '') || dataUrl.length > 200_000 || dataUrl.length < MIN_THUMBNAIL_CHARS) return false;
  return guard(() => { storage.setItem(THUMB_PREFIX + path, dataUrl); return true; }, false);
}

export function readThumbnail(path, storage = defaultStorage()) {
  return guard(() => storage.getItem(THUMB_PREFIX + path) || null, null);
}
