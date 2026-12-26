// The sketch being drawn, kept in this browser until Finish or Discard (sketcher audit, 2026-12-24): it is in no MT text before that, so a reload lost it.
// It is only offered back: nothing is put in the file by itself. Pure but for the storage passed in: ui/test-sketch-drafts.mjs.
const PREFIX = 'mt-studio.sketch-draft.v1:', MAX_CHARS = 1_000_000;
const guard = (run, fallback) => { try { return run(); } catch { return fallback; } };
const defaultStorage = () => (typeof window !== 'undefined' ? window.localStorage : null);
const waiting = new Set();      // the files whose kept sketch is on offer: another sketch does not write over it before that is answered
const listeners = new Set();
export const onSketchDrafts = run => { listeners.add(run); return () => listeners.delete(run); };

export function saveSketchDraft(path, session, checkpoint, storage = defaultStorage(), now = Date.now()) {
  if (!path || !checkpoint?.model || waiting.has(path)) return false;
  const { checkpoint: _old, restoreKey: _key, ...rest } = session;
  const text = guard(() => JSON.stringify({ savedAt: now, session: rest, checkpoint: { ...checkpoint, history: [], future: [] } }), '');
  if (!text || text.length > MAX_CHARS) return false;
  return guard(() => { storage.setItem(PREFIX + path, text); return true; }, false);
}
export function readSketchDraft(path, storage = defaultStorage()) {
  return guard(() => { const row = JSON.parse(storage.getItem(PREFIX + path) || 'null'); return Array.isArray(row?.checkpoint?.model?.items) && row.session?.plane ? row : null; }, null);
}
export function clearSketchDraft(path, storage = defaultStorage()) {
  waiting.delete(path); guard(() => storage.removeItem(PREFIX + path)); listeners.forEach(run => run());
}
export function moveSketchDraft(from, to, storage = defaultStorage()) {
  guard(() => { const text = storage.getItem(PREFIX + from); if (text && from !== to) { storage.setItem(PREFIX + to, text); storage.removeItem(PREFIX + from); } });
}
export const holdSketchDraft = path => { waiting.add(path); };
export const releaseSketchDraft = path => { waiting.delete(path); };

// The kept sketch as an offer. `current`: the sketch as the file has it now (the session Edit sketch would open), or null when it is not in the file.
const LISTS = ['entities', 'dimensions', 'angles', 'counts', 'sizes', 'references', 'sketches', 'curves', 'axes', 'marks'];
const listsOf = session => JSON.stringify(LISTS.map(key => (session?.[key] || []).map(text => String(text).replace(/\s+/g, ' ').trim())));
export function draftOffer(draft, current, clock = at => new Date(at).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })) {
  const name = draft.session.name, when = clock(draft.savedAt);
  if (!name) return { title: 'An unfinished sketch was kept', text: `The new sketch you were drawing on ${when} was not finished.`, changed: false, session: draft.session };
  if (!current) return { title: `Unfinished changes to ${name} were kept`, text: `They are from ${when}. ${name} is no longer in this file: Restore opens them as a new sketch.`, changed: true, session: { ...draft.session, name: undefined, editPath: undefined, source: null } };
  const changed = listsOf(current) !== listsOf(draft.session);
  return { title: `Unfinished changes to ${name} were kept`, changed, session: { ...current, ...Object.fromEntries(LISTS.map(key => [key, draft.session[key] || current[key]])) },
    text: `They are from ${when}.${changed ? ` ${name} has changed in the file since then: if you restore them, Finish puts your older drawing in place of the one in the file.` : ''}` };
}
