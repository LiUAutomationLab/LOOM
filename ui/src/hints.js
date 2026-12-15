// Plain-language guidance for an action that could not run. Each says why and what to do next, so a key press or a
// click is never silently ignored. `showHint` raises it as a notice; the app shows it in the toast.

export const HINTS = {
  copied: 'Copied to the clipboard.',
  copyFailed: 'The browser did not allow copying. Select the table and copy it by hand.',
  noModel: 'Open a model first. This needs one.',
  needs3d: 'This shortcut works in the 3D view. Open the model view first (Part, Assembly or Document, the first button at the top).',
  noSelection: action => `Select a feature in the Browser first, then ${action === 'delete' ? 'press Delete to remove it' : !action || action === 'rename' ? 'press F2 to rename it' : 'click the command again'}.`,   // Audit AS-016: a ribbon command (Replace component, Component pattern, Change part size) is not told to press F2
};

export function hintFor(kind, detail) {
  const hint = HINTS[kind];
  return typeof hint === 'function' ? hint(detail) : hint || '';
}

export function showHint(kind, detail) {
  const text = hintFor(kind, detail);
  if (text && typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text } }));
}

// Any plain notice, for code that has the text already (a finished download, for example).
export const notify = text => { if (text && typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('mt-hint', { detail: { text } })); };

// Every open model keeps its 3D view and Browser mounted, and their listeners hear the window-wide commands (Drive joints opens the
// Parameters dialog with mt-open-parameters). Only the view on screen may answer with a hint: the models kept open in other tabs have no
// tools and each said "Open a model first" while a model was open in front (three files open, three toasts: hands-on HA-18, 2026-12-08).
export const hintFromView = (onScreen, kind) => (onScreen ? kind : null);
