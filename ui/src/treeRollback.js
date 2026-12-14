// The roll-back bar in the Browser's Features list, as in SolidWorks: a line under the last feature that is built. Dragging it up rolls
// the model back (the History marker, historyMarker.js); the rows under it are greyed and not built. It is the same marker as the History
// strip's bar, so both always agree. Plain functions so they can be tested without a browser (test-tree-rollback.mjs).
import { replayFeatures } from './featureReplay.js';

// The marker as it is used: a feature name, or null for the end (no marker, a marker on the last feature, or one naming a feature gone since).
export function effectiveMarker(modules = [], marker = null) {
  const features = replayFeatures(modules);
  const at = marker ? features.findIndex(row => row.name === marker) : -1;
  return at === -1 || at === features.length - 1 ? null : marker;
}

// The modules the bar leaves out (after the marker, in the file's order), as history.upto leaves them out. Empty at the end.
export function rolledNames(modules = [], marker = null) {
  const name = effectiveMarker(modules, marker);
  const at = name ? modules.findIndex(row => row.name === name) : -1;
  return new Set(at === -1 ? [] : modules.slice(at + 1).map(row => row.name));
}

// Where a drag of the bar lands. `row` is the module whose tree row is under the pointer (null: above every row when `above`, else past
// the last); `lower` says the pointer is in that row's lower half, so the bar goes after it, else before it. Returns the marker: the last
// feature at or before that place (at least the first feature), or null for the end.
export function barTarget(modules = [], row = null, lower = true, { above = false } = {}) {
  const features = replayFeatures(modules);
  if (!features.length) return null;
  if (!row) return above ? features[0].name : null;
  const order = new Map(modules.map((module, index) => [module.name, index]));
  const at = order.get(row);
  if (at === undefined) return null;
  const limit = lower ? at : at - 1;
  const before = features.filter(feature => order.get(feature.name) <= limit);
  const name = (before[before.length - 1] || features[0]).name;
  return name === features[features.length - 1].name ? null : name;
}

// The arrow keys, Home and End on the focused bar: one feature up or down, the first feature, the end.
export function stepMarker(modules = [], marker = null, key = 'ArrowUp') {
  const features = replayFeatures(modules), count = features.length;
  if (!count) return null;
  const current = effectiveMarker(modules, marker);
  const at = current ? features.findIndex(row => row.name === current) + 1 : count;   // 1..count, count = the end
  const next = { ArrowUp: at - 1, ArrowDown: at + 1, Home: 1, End: count, PageUp: at - 5, PageDown: at + 5 }[key];
  if (next === undefined) return current;
  const clamped = Math.min(Math.max(next, 1), count);
  return clamped >= count ? null : features[clamped - 1].name;
}

// The tree row the bar is drawn under: the marker's row, or, when the marker is a module the Features list does not show (a point or
// plane in Reference), the last shown module before it. `shown` are the names the Features list draws. null: the bar goes at the end.
export function barRow(modules = [], marker = null, shown = new Set()) {
  const name = effectiveMarker(modules, marker);
  if (!name) return null;
  const at = modules.findIndex(row => row.name === name);
  for (let index = at; index >= 0; index -= 1) if (shown.has(modules[index].name)) return modules[index].name;
  return '';   // before every shown row: the bar goes at the top
}

// The one-time tip under the bar (proposal 3, 2026-12-06): a thin bar at the end does not say it can be dragged, so the first time a
// model with three or more features is open, a short tip says so, until Got it, Show me, or the first move of the bar. Shown only with
// the bar at the end and still, and not while the list is filtered.
export const ROLL_TIP_KEY = 'mt-rollback-tip-seen';
export const showRollTip = ({ features = 0, seen = false, rolled = false, dragging = false, filtering = false } = {}) =>
  !seen && !rolled && !dragging && !filtering && features >= 3;

// Which row a drag of the bar is over, from the rows' boxes (the DOM is read by the tree; this decides). `rows` are the rows of one list in
// screen order: { module, top, bottom, first?, open? }. A row inside an open folder or group is indented, so the row is found by its height
// alone, never by a point near the left edge (that missed every row inside an open folder). The head of an open folder or group stands for
// its first member: the bar under that head is before the first member. A closed head stands for its last member (`module`).
// Returns { row, lower } for barTarget, or null when no row is at that height.
export function pointRow(rows = [], y = 0) {
  let hit = null;
  for (const row of rows) if (row.bottom > row.top && y >= row.top && y < row.bottom) hit = row;   // the last match is the innermost
  if (!hit) return null;
  if (hit.open && hit.first) return { row: hit.first, lower: false };
  return { row: hit.module, lower: y > hit.top + (hit.bottom - hit.top) / 2 };
}

// Where the bar is drawn in an assembly, whose build order runs across Components, Mates and Features (one marker for all three). Each
// section draws the bar at its own cut (barRow over its own names), but only where that says something: the section has rows on both
// sides of the cut, or it holds the last built feature. A section that is wholly built and ends before the cut, or wholly rolled back,
// draws none (its rows are plain or greyed). `sections` maps a section key to its shown names; returns key -> barRow value (absent: no bar).
export function sectionBars(modules = [], marker = null, sections = {}) {
  const rolled = rolledNames(modules, marker);
  const order = new Map(modules.map((module, index) => [module.name, index]));
  const latest = names => names.reduce((best, name) => (best === null || order.get(name) > order.get(best) ? name : best), null);
  const built = Object.fromEntries(Object.entries(sections).map(([key, names]) => [key, names.filter(name => order.has(name) && !rolled.has(name))]));
  const last = latest(Object.values(built).flat());   // the last built row shown in any section: its section draws the bar
  const out = {};
  for (const [key, names] of Object.entries(sections)) {
    if (!built[key].length) continue;
    const cut = names.some(name => rolled.has(name));
    if (cut || built[key].includes(last)) out[key] = barRow(modules, marker, new Set(names));
  }
  if (!Object.keys(out).length) {   // nothing shown is built (rolled back to before every row): the bar sits at the top of the first section
    const first = Object.entries(sections).find(([, names]) => names.length);
    if (first) out[first[0]] = '';
  }
  return out;
}
