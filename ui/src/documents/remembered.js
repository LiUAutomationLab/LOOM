// The document the Documents workspace remembers (localStorage mt-docs.path) may have been deleted or moved since (DOC-060): the server then says
// "There is no document <path>." That path is forgotten, with a short notice, instead of an error on every visit.
export const PATH_KEY = 'mt-docs.path';

export const isGone = message => /^There is no document\b/.test(String(message || '').trim());

export const goneNotice = path => `${path} is no longer in the library, so it was closed.`;

export function forgetPath(storage = globalThis.localStorage) {
  try { storage?.removeItem(PATH_KEY); } catch { /* nothing remembered */ }
}
