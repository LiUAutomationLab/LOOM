// The unsaved text of a document, with its undo steps, so a document is edited in the same code editor as a model (ModelSource.jsx). The steps
// are kept here, outside React, by document: going to Design and back, or to another document and back, loses nothing that was typed.
const DRAFTS = new Map();
const STEP_MS = 700, MOST = 200;   // letters typed within this time are one undo step

/** The draft of a document as the server read it. Text that was not changed follows the file; changed text is kept, with the hash it was started from. */
export function draftFor(doc, drafts = DRAFTS) {
  if (!doc?.path || typeof doc.source !== 'string') return null;
  const old = drafts.get(doc.path);
  if (old && old.base === doc.content_hash) return old;
  if (old && old.text !== old.saved && old.text !== doc.source) return old;   // changed here and on disk: saving is refused until the person reads it again
  const same = old && old.text === doc.source;                                // just saved: undo still goes back past the save
  const next = { text: doc.source, saved: doc.source, base: doc.content_hash, past: same ? old.past : [], future: same ? old.future : [], at: 0 };
  drafts.set(doc.path, next);
  return next;
}

export function typed(draft, text, now = Date.now()) {
  if (text === draft.text) return draft;
  const joins = now - draft.at < STEP_MS && draft.past.length > 0 && Math.abs(text.length - draft.text.length) === 1;
  return { ...draft, text, past: joins ? draft.past : [...draft.past, draft.text].slice(-MOST), future: [], at: now };
}
export const undone = draft => draft.past.length ? { ...draft, text: draft.past.at(-1), past: draft.past.slice(0, -1), future: [draft.text, ...draft.future], at: 0 } : draft;
export const redone = draft => draft.future.length ? { ...draft, text: draft.future[0], past: [...draft.past, draft.text], future: draft.future.slice(1), at: 0 } : draft;
export const isChanged = draft => Boolean(draft) && draft.text !== draft.saved;

export const keepDraft = (path, draft, drafts = DRAFTS) => { drafts.set(path, draft); return draft; };
export const draftOf = (path, drafts = DRAFTS) => drafts.get(path) || null;   // the newest text, also typed after a callback was made
export const dropDraft = (path, drafts = DRAFTS) => { drafts.delete(path); };
export const changedPaths = (drafts = DRAFTS) => new Set([...drafts].filter(([, draft]) => isChanged(draft)).map(([path]) => path));
