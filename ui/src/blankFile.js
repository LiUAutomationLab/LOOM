// The blank file that New, the plus button and a build from the Chat open: a draft called Untitled that git leaves out (blank_files.py).
// An empty one is used again; Untitled 2 is made only when Untitled holds something. It becomes a real file of a project when it is said what it is.

// this page, for the list of files each open page has (open_files.py)
export const PAGE_ID = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;

const BLANK = /^User Library\/(Untitled\d{0,3})\/\1\.mt$/;      // the names the server keeps for them: no project can have one
export const isBlankFile = path => BLANK.test(path || '');
// The name on screen: MT names hold no space, so Untitled2 is written Untitled 2.
export const shownName = path => {
  const stem = String(path || '').split('/').pop().replace(/\.mt$/, '');
  return isBlankFile(path) ? stem.replace(/^Untitled(\d+)$/, 'Untitled $1') : stem;
};

// The files with edits this window has not saved: on disk they may still look empty. App.jsx says which.
let unsaved = () => [];
export const tellUnsaved = ask => { unsaved = ask; };

// Open the empty Untitled that is there, or a new one. `project`: the one open now, remembered as the place the file goes; `holds`: a file that is
// in use whatever the disk says. Returns the server's answer: { source_path, reused, project, entry, ... }.
export async function openBlankFile(api, { project = '', holds = [] } = {}, target = globalThis.window) {
  const result = await api('/api/library/blank', { method: 'POST', body: JSON.stringify({ page: PAGE_ID, project, unsaved: [...new Set([...unsaved(), ...holds])] }) });
  if (!result.reused) {
    const added = result.library_entry ? { entry: result.library_entry, folders: result.library_folders, project: result.library_entry.project, draft: true } : null;
    target?.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_source_path: result.source_path, added } }));
  }
  return result;
}

// Save the file that is on screen and wait until it is on disk; throws when it could not be saved (the workspace says why in a notice).
export function savedNow(path, target = globalThis.window, wait = 20_000) {
  return new Promise((resolve, reject) => {
    const done = event => { if (event.detail?.path !== path) return; stop(); resolve(); };
    const timer = setTimeout(() => { stop(); reject(new Error(`${shownName(path)} could not be saved, so it stays a draft. Save it (Ctrl+S), then choose again.`)); }, wait);
    const stop = () => { clearTimeout(timer); target.removeEventListener('mt-file-saved', done); };
    target.addEventListener('mt-file-saved', done);
    target.dispatchEvent(new Event('mt-save'));
  });
}
