import { useSyncExternalStore } from 'react';

// The sketches that are open with changes nobody finished yet, per file: { path: { '2d': 'Sketch1', '3d': 'New 3D sketch' } }. They are in no MT
// text until Finish, so the tab strip, the leave-page warning and the closing of a tab ask here. And the 3D sketch of a file whose 3D view is off
// the screen (its Code view is up): kept here until the view is back. A 2D sketch is kept in its own session (LibraryWorkspace's `sketch`).
let open = {}, parked = {};
const listeners = new Set();
const tell = () => listeners.forEach(run => run());

export function noteOpenWork(path, kind, name) {      // `name`: the changed sketch's name, or '' when there is nothing to lose
  if (!path || (open[path]?.[kind] || '') === (name || '')) return;
  const { [kind]: _was, ...rest } = open[path] || {}, { [path]: _file, ...others } = open, now = name ? { ...rest, [kind]: name } : rest;
  open = Object.keys(now).length ? { ...others, [path]: now } : others;
  tell();
}
export function forgetOpenWork(path) {      // the tab is closed
  delete parked[path];
  if (!open[path]) return;
  const { [path]: _gone, ...rest } = open; open = rest;
  tell();
}
export const openWorkNames = path => Object.values(open[path] || {});
export const useOpenWork = () => useSyncExternalStore(listener => { listeners.add(listener); return () => listeners.delete(listener); }, () => open);

// The files with something to lose: unsaved MT text, or an open sketch with changes.
export const withOpenWork = (dirty, work) => Object.keys(work).length ? { ...dirty, ...Object.fromEntries(Object.keys(work).map(path => [path, true])) } : dirty;

export const closeQuestion = (file, names) => ({ title: `Close ${file}?`,
  message: `${names.map((name, at) => at ? name.replace(/^The /, 'the ') : name).join(' and ')} ${names.length > 1 ? 'are' : 'is'} open and not finished. Closing loses what you drew there.` });

export const parkSketch3D = (path, held) => { if (held) parked[path] = held; else delete parked[path]; };
export const parkedSketch3D = path => parked[path] || null;
