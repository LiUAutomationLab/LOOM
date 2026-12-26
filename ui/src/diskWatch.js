import { api } from './model.js';

// Files written outside the Studio (an agent, a script, an editor, git): the Library list and the open models follow them. Before, a new project
// showed only after Ctrl+R and an open model kept its old text until File > Reload from disk (chair findings, 2026-12-23).
// The server is asked every few seconds while the page is shown, and at once when the window comes back to the front.
//   mt-library-changed            the list of files is not the one last heard of
//   mt-file-changed-on-disk       { path, hash }: an open file's text is not the one it was opened or saved with. The workspace reloads it, or says
//                                 so when it holds unsaved changes (LibraryWorkspace)
export const DISK_POLL_MS = 4000, AGAIN_MS = 700;

const open = new Map();      // path -> () => the content hash of the text the workspace holds, or null while it is saving or building

/** An open model says which text it holds. Returns the call that takes it out again. */
export function keepWithDisk(path, hashOf) {
  open.set(path, hashOf);
  return () => { if (open.get(path) === hashOf) open.delete(path); };
}

/** One look at the answer, against what was heard before. A file is told of only when two looks agree, so a save on its way (written, not yet
    answered) is not taken for a change by someone else; and once per version. Returns { library, files, again }. */
export function compareDisk(seen, reply, held) {
  const library = seen.library !== undefined && reply.library !== seen.library, files = [];
  let again = false;
  seen.library = reply.library;
  for (const [path, hash] of Object.entries(reply.files || {})) {
    const mine = held(path);
    if (!hash || !mine || hash === mine) { seen.maybe.delete(path); if (hash && hash === mine) seen.told.delete(path); continue; }
    if (seen.told.get(path) === hash) continue;
    if (seen.maybe.get(path) !== `${hash}|${mine}`) { seen.maybe.set(path, `${hash}|${mine}`); again = true; continue; }
    seen.maybe.delete(path); seen.told.set(path, hash);
    files.push({ path, hash });
  }
  return { library, files, again };
}

export function watchDisk({ ask = api, env = globalThis, every = DISK_POLL_MS } = {}) {
  const seen = { library: undefined, maybe: new Map(), told: new Map() };
  let stopped = false, timer = 0, asking = false;
  const shown = () => env.document?.visibilityState !== 'hidden';
  const look = async () => {
    env.clearTimeout(timer);
    if (stopped || asking) return;
    let wait = every;
    if (shown()) {
      asking = true;
      try {
        const reply = await ask(`/api/library/changes?${new URLSearchParams([...open.keys()].map(path => ['open', path]))}`);
        if (stopped) return;
        const found = compareDisk(seen, reply, path => open.get(path)?.());
        if (found.library) env.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { disk: true } }));
        for (const file of found.files) env.dispatchEvent(new CustomEvent('mt-file-changed-on-disk', { detail: file }));
        if (found.again) wait = AGAIN_MS;
      } catch { /* the server is restarting or away: ask again later */ }
      finally { asking = false; }
    }
    if (!stopped) timer = env.setTimeout(look, wait);
  };
  look();
  env.document?.addEventListener?.('visibilitychange', look);
  env.addEventListener?.('focus', look);
  return () => { stopped = true; env.clearTimeout(timer); env.document?.removeEventListener?.('visibilitychange', look); env.removeEventListener?.('focus', look); };
}
