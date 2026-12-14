// Feature-only preview while editing (Round 3 PF-031, 2026-12-09). A live preview applied the change to the draft and built the whole model;
// warm, the call cache rebuilt only what the change reaches, but every later feature was still evaluated, meshed and sent. SolidWorks rolls
// the tree back to the feature being edited while its PropertyManager is open; so does this: a panel's preview edit goes to /edit with
// build_upto (mtstudio/studio/edit_rollback.py), which builds the draft only up to the edited feature (history.upto, the roll-back bar's own
// cut): the feature's result over the held model before it. The reply stands for the draft, so the 3D view shows it with no second request.
// OK (a final edit) is sent without it and the whole model builds once.
import { replayFeatures } from './featureReplay.js';

/** The feature the 3D view should roll back to while `editing` is open, or null: only a feature that has later features and is not already
 *  behind the roll-back bar (`marker`, null = the end), and only with the preference on. */
export function editRollbackTo({ editing, modules = [], marker = null, on = true }) {
  if (!on || !editing?.name) return null;
  const features = replayFeatures(modules), at = features.findIndex(row => row.name === editing.name);
  if (at < 0 || at === features.length - 1) return null;   // not a feature of the History (a plane, a point), or the last one: nothing later to leave out
  const end = marker ? features.findIndex(row => row.name === marker) : features.length - 1;
  return end >= 0 && at >= end ? null : editing.name;   // at or past the bar already: the view builds no further than the bar
}

// The feature being edited with its preview rolled back, per open file: the Browser sets it while an Edit panel is open, the draft editor
// (useModelEditing) reads it when it sends a panel's preview.
const rolled = new Map();
export const editRollbackFor = path => rolled.get(path || '') || null;
export function setEditRollback(path, name) { if (name) rolled.set(path || '', name); else rolled.delete(path || ''); }

/** What /edit is asked to build for this change: up to the edited feature for a panel's preview (an edit in a group, not its final OK). */
export const buildUptoFor = (path, { group = null, final = false } = {}) => (group && !final ? editRollbackFor(path) : null);
