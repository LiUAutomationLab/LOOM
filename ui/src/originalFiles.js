// A file opened from disk stays linked to its original, so a Save writes the original too (File > Open, Ctrl+O, a dropped file).
//
// A web page is never given a file's path, and the Studio server only reads and writes the library, so the link is the browser's own file handle
// (the File System Access API: Chrome, Edge). The handle can write back to exactly that file, and only after the browser's own permission prompt.
// Other browsers have no handle: the file is opened as a copy in User Library, as before.
//
// What is linked: the model file picked or dropped, under the library path it opened as. Nothing is linked when the copy had to be renamed (its text
// no longer matches the original). A save writes the saved text to the original unless the original changed outside MT Studio since it was linked or
// last written: then it is left alone and the link is dropped (a different program's work is never overwritten).
//
// The handles are kept in the browser's IndexedDB, so the link survives a reload; the permission is asked again when needed.
const DB_NAME = 'mt-original-files', STORE = 'links';
const memory = new Map();   // library path -> { handle, lastModified, crlf, name }

export const supported = () => typeof globalThis.showOpenFilePicker === 'function';

const database = () => new Promise(resolve => {
  if (typeof globalThis.indexedDB === 'undefined') { resolve(null); return; }
  try {
    const request = globalThis.indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore(STORE);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => resolve(null);
  } catch { resolve(null); }
});
const keep = (mode, run) => database().then(db => db && new Promise(resolve => {
  try { const request = run(db.transaction(STORE, mode).objectStore(STORE)); request.onsuccess = () => resolve(request.result); request.onerror = () => resolve(null); } catch { resolve(null); }
}));

const normal = text => String(text || '').replace(/\r\n/g, '\n');

// Remember that library file `path` came from `handle` (its File `file`, as it was when opened).
export async function link(path, handle, file) {
  const entry = { handle, lastModified: file.lastModified, crlf: /\r\n/.test(await file.text()), name: handle.name || file.name };
  memory.set(path, entry);
  await keep('readwrite', store => store.put(entry, path));
  return entry.name;
}

export async function linkOf(path) {
  if (memory.has(path)) return memory.get(path);
  const stored = await keep('readonly', store => store.get(path));
  if (stored?.handle) { memory.set(path, stored); return stored; }
  return null;
}

export async function unlink(path) {
  memory.delete(path);
  await keep('readwrite', store => store.delete(path));
}

export async function links() {
  const paths = new Set(memory.keys());
  const stored = await keep('readonly', store => store.getAllKeys());
  for (const key of stored || []) paths.add(key);
  return paths;
}

// Write the text a Save just kept to the original. Resolves { status, name, message? }: 'none' (not linked), 'written', 'denied' (the browser did not allow
// writing), 'changed' (the original was changed elsewhere: left alone, link dropped) or 'failed'.
export async function writeBack(path, text) {
  const entry = await linkOf(path);
  if (!entry) return { status: 'none' };
  const { handle, name } = entry;
  try {
    let permission = await handle.queryPermission?.({ mode: 'readwrite' });
    if (permission !== 'granted') permission = await handle.requestPermission?.({ mode: 'readwrite' });
    if (permission !== 'granted') return { status: 'denied', name };
    const now = await handle.getFile();
    if (now.lastModified !== entry.lastModified && normal(await now.text()) !== normal(text)) {   // changed by something else since we last saw it
      await unlink(path);
      return { status: 'changed', name };
    }
    const writable = await handle.createWritable();
    await writable.write(entry.crlf ? normal(text).replace(/\n/g, '\r\n') : text);   // the original's own line endings
    await writable.close();
    entry.lastModified = (await handle.getFile()).lastModified;
    memory.set(path, entry);
    await keep('readwrite', store => store.put(entry, path));
    return { status: 'written', name };
  } catch (failure) {
    return { status: 'failed', name, message: failure?.message || String(failure) };
  }
}

// The line for the status bar after a save.
export function writtenNotice(result) {
  if (result.status === 'written') return `MT file saved, and the original ${result.name} updated.`;
  if (result.status === 'denied') return `MT file saved. The original ${result.name} was not updated: the browser did not allow writing to it (Save again to be asked).`;
  if (result.status === 'changed') return `MT file saved. The original ${result.name} was changed outside MT Studio since it was opened, so it was left as it is and is no longer linked. Open it again with File > Open to link it afresh.`;
  if (result.status === 'failed') return `MT file saved. The original ${result.name} could not be written: ${result.message}`;
  return '';
}
