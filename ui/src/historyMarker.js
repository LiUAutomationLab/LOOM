// The History strip's roll marker: "Roll History Marker Here" on a feature makes new features go in right after it instead of at the end.
// One marker per open file; null means the end. Readers listen to 'mt-history-marker'.
const markers = new Map();

export const historyMarker = path => markers.get(path || '') || null;

export function setHistoryMarker(path, name) {
  if (name) markers.set(path || '', name); else markers.delete(path || '');
  window.dispatchEvent(new CustomEvent('mt-history-marker', { detail: { path: path || '', name: name || null } }));
}

// A move of the marker the user made (the Browser's bar, the History strip, Roll to end, a Problems fix, a feature added at the marker): the same as
// setHistoryMarker, and the Browser keeps it in the file (document.rollback.set) so the file opens rolled back as it was left. A rollback only
// for a while (editing a sketch before the marker) uses setHistoryMarker, so the file is not written.
export function rollTo(path, name) {
  setHistoryMarker(path, name);
  window.dispatchEvent(new CustomEvent('mt-history-roll', { detail: { path: path || '', name: name || null } }));
}

// While the Browser's roll-back bar is dragged, the 3D view shows the model rolled to where the bar is, without moving the marker:
// { name } (name null = the end) until the drag ends; undefined when no drag is on. Readers listen to 'mt-history-preview'.
const previews = new Map();
export const historyPreview = path => previews.get(path || '');
export function setHistoryPreview(path, name) {
  if (name === undefined) previews.delete(path || ''); else previews.set(path || '', { name: name || null });
  window.dispatchEvent(new CustomEvent('mt-history-preview', { detail: { path: path || '' } }));
}

// Every way of adding a feature follows the marker the same way (Ribbon panel, 3D and 2D sketch Finish, Paste, Plane on face, the appearance
// and material dialogs): the new feature goes in right after the feature the marker sits on, so the model rolled back to the marker builds
// it, and the marker then moves onto it. These three are the one place that knows how.
// The feature the marker sits on, when it still names a module of the file (a module deleted since leaves the marker pointing nowhere).
export function markerAnchor(path, modules) {
  const name = historyMarker(path);
  return name && (modules || []).some(module => module.name === name) ? name : null;
}

// After an insert that went in after `anchor`: when the marker was on that feature it moves onto the new one (`name`: what the command made).
export function followMarker(path, anchor, name) {
  if (name && anchor && historyMarker(path) === anchor) rollTo(path, name);
}

// Run a command that adds one feature (module.insert, sketch.commit for a new sketch, sketch3d.commit for a new one, module.plane_on_face):
// an explicit `after` wins, else the marker's feature; the marker follows the new feature named in the command's result. Not for edits.
export async function runAtMarker(tools, command, params = {}) {
  const path = tools.path || '';
  const anchor = params.after || markerAnchor(path, tools.modules);
  const result = await tools.run(command, anchor ? { ...params, after: anchor } : params);
  followMarker(path, anchor, result?.name);
  return result;
}

// Copy on a module, body or History chip; Paste inserts the same class with the same inputs after the module pasted on.
export const moduleClipboard = { value: null };
