// Work that is kept on disk so it is not lost (mtstudio/harness/unfinished.py): a copy of every unsaved draft of this page, and what an
// agent made and never handed in because its app closed or the Studio restarted.
import { api } from './model.js';
import { saveDraft, setDraftMirror, takeDiskDrafts } from './workspaceMemory.js';

const ROUTE = '/api/library/unfinished';
const post = body => api(ROUTE, { method: 'POST', body: JSON.stringify(body) });

export function startDraftMirror(send = post) {
  const last = new Map();      // one file's copies go one after another, so an older text never lands on a newer one
  setDraftMirror((path, source, savedAt) => {
    const next = (last.get(path) || Promise.resolve()).then(() => send({ act: 'keep', source_path: path, source, saved_at: savedAt })).catch(() => {});
    last.set(path, next);
  });
}

// What agents left unfinished; the drafts on disk that this browser lacks are taken in on the way.
export async function readUnfinished(ask = api) {
  const found = await ask(ROUTE);
  takeDiskDrafts(found.pages || []);
  return found.work || [];
}

// Its files are in the Library again, and its changes are unsaved drafts to open. Returns the path to open first, or ''.
export async function bringBack(id, send = post, keep = saveDraft) {
  const found = await send({ act: 'bring_back', id });
  for (const { path, source } of found.drafts || []) keep(path, source, null);
  globalThis.window?.dispatchEvent(new CustomEvent('mt-library-changed', { detail: {} }));
  return { ...found, open: found.open || found.drafts?.at(-1)?.path || '' };
}

export const dropUnfinished = (id, send = post) => send({ act: 'drop', id });
