// The freeze bar in the Browser (Round 3 PF-057, 2026-12-09). SolidWorks' freeze bar keeps the features above it as they are: they are not
// rebuilt, so a slow model rebuilds only what is below the bar. The file keeps `freeze "feature";` (document.freeze.set,
// mtstudio/studio/studio_document.py) and the build answers every module down to that feature with its last result, even when a
// parameter it reads has changed (editing its own lines builds it again). The Browser draws the bar under that feature and marks the rows.

/** The frozen modules: from the top of the list down to `bar`, in the order the file has them; empty without a bar (or a bar on a
 *  feature that is gone). Suppressed modules build nothing and are left out. */
export function frozenNames(modules = [], bar = null) {
  const at = bar ? modules.findIndex(module => module.name === bar) : -1;
  return new Set(at < 0 ? [] : modules.slice(0, at + 1).filter(module => !module.suppressed).map(module => module.name));
}

/** The freeze items of a feature's right-click menu. */
export function freezeItems(module, bar = null) {
  if (!module || module.suppressed) return [];
  return [...(bar === module.name ? [] : [{ id: 'freezeHere', label: 'Freeze up to here' }]), ...(bar ? [{ id: 'unfreeze', label: 'Unfreeze all' }] : [])];
}

/** The command a freeze item runs: [command, params]. */
export const freezeCommand = (id, module) => (id === 'freezeHere' ? ['document.freeze.set', { name: module.name }] : ['document.freeze.set', {}]);

// Dragging the bar (PF-057 round 4, 2026-12-09), as the roll-back bar is dragged (treeRollback.pointRow finds the row under the pointer).
// `row` is the module whose tree row is under the pointer (null: above every row when `above`, else past the last); `lower` says the pointer
// is in that row's lower half, so the bar goes after it, else before it. Returns the module the bar goes under: the last one that is not
// suppressed at or before that place, or null when that is above every module (nothing frozen).
export function freezeTarget(modules = [], row = null, lower = true, { above = false } = {}) {
  const live = modules.filter(module => !module.suppressed);
  if (!live.length) return null;
  if (!row) return above ? null : live[live.length - 1].name;
  const order = new Map(modules.map((module, index) => [module.name, index]));
  const at = order.get(row);
  if (at === undefined) return null;
  const limit = lower ? at : at - 1;
  const before = live.filter(module => order.get(module.name) <= limit);
  return before.length ? before[before.length - 1].name : null;
}

/** The arrow keys on the focused bar: one module up or down (not suppressed); Home: nothing frozen; End: everything. */
export function freezeStep(modules = [], bar = null, key = 'ArrowUp') {
  const live = modules.filter(module => !module.suppressed).map(module => module.name);
  if (!live.length) return null;
  const at = bar ? live.indexOf(bar) : -1;      // -1: nothing frozen
  const next = { ArrowUp: at - 1, ArrowDown: at + 1, Home: -1, End: live.length - 1 }[key];
  if (next === undefined) return bar;
  const clamped = Math.min(Math.max(next, -1), live.length - 1);
  return clamped < 0 ? null : live[clamped];
}

/** The tree row the bar is drawn under: the bar's module, or the last module before it the Features list shows (`shown`); '' for the
 *  top of the list; null: no bar. A bar on a reference point or a sketch folded under its feature was drawn nowhere before. */
export function freezeRow(modules = [], bar = null, shown = new Set()) {
  if (!bar) return null;
  const at = modules.findIndex(module => module.name === bar);
  if (at < 0) return null;
  for (let index = at; index >= 0; index -= 1) if (shown.has(modules[index].name)) return modules[index].name;
  return '';
}

/** The command a drag or a key ends with: [command, params], or null when the bar did not move. */
export const freezeMove = (bar = null, to = null) => ((bar || null) === (to || null) ? null : ['document.freeze.set', to ? { name: to } : {}]);
