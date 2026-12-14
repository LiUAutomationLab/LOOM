// The Start screen's Recent list: recent and unsaved work in one list (see StartScreen.jsx).

export const RECENT_SHOWN = 8;
export const fileName = path => path.split('/').pop().replace(/\.mt$/, '');

// Models with unsaved edits in this browser first (newest edit first), then the other models opened, newest first.
export function workRows(recent, drafts) {
  const unsaved = [...drafts].sort((a, b) => (b.savedAt || 0) - (a.savedAt || 0)).map(draft => ({ path: draft.path, at: draft.savedAt, draft }));
  const seen = new Set(unsaved.map(row => row.path));
  const opened = recent.filter(row => !seen.has(row.path)).sort((a, b) => (b.openedAt || 0) - (a.openedAt || 0))
    .map(row => ({ path: row.path, at: row.openedAt }));
  return [...unsaved, ...opened];
}

// The project folder, shown only when it says something the name does not (Robotics/UR10e, not IPhone18Pro/IPhone18Pro).
export function projectOf(path) {
  const parts = path.split('/'), folder = parts.length > 2 ? parts[parts.length - 2] : '';
  return folder && folder.toLowerCase() !== fileName(path).toLowerCase() ? folder : '';
}
