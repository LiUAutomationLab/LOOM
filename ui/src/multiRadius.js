// A fillet with a radius per edge (Audit PF-007, 2026-12-08), as SolidWorks' constant-size fillet with Multiple radius: one radius box per picked
// edge, in the panel and as a callout beside the edge in the 3D view, and Multiple radius as a tick of the Fillet panel. The MT classes stay as they
// are: the tick switches the panel between FilletEdges (one radius) and FilletMultiRadius (`radii`, one per `at` point, or one for all).
import { countPicks, parseDirectedPicks } from './moduleCommands.js';

const ONE = 'Geometry.Operations.FilletEdges', MANY = 'Geometry.Operations.FilletMultiRadius';
const short = cls => String(cls || '').split('.').pop();

// The tick a panel shows: { label, on, other } (other: the class the tick switches to), or null for a class without one.
export function radiusToggleFor(cls) {
  if (short(cls) === 'FilletEdges') return { label: 'Multiple radius', on: false, other: MANY };
  if (short(cls) === 'FilletMultiRadius') return { label: 'Multiple radius', on: true, other: ONE };
  return null;
}

// Whether a row is the per-edge radius list (drawn as one box per picked edge, not a typed list).
export const perEdgeRow = (cls, name) => short(cls) === 'FilletMultiRadius' && name === 'radii';

// The items of a plain list "[5 mm, 3 mm]" as text; [] for an empty field; null for anything else (an expression the boxes cannot edit).
export function listItems(text) {
  const value = String(text ?? '').trim();
  if (!value) return [];
  if (!value.startsWith('[') || !value.endsWith(']')) return null;
  const inner = value.slice(1, -1).trim();
  if (!inner) return [];
  const items = inner.split(',').map(item => item.trim());
  return items.every(item => item && !/[[\]()]/.test(item)) ? items : null;
}
const listText = items => `[${items.join(', ')}]`;

// The values the tick carries across: one radius becomes the list of one (it applies to every edge), and back the first radius of the list.
export function carryRadius(fromCls, values = {}) {
  if (short(fromCls) === 'FilletEdges') { const radius = String(values.radius ?? '').trim(); return { ...values, radii: radius ? listText([radius]) : '' }; }
  if (short(fromCls) === 'FilletMultiRadius') { const first = (listItems(values.radii) || [])[0]; return { ...values, radius: first || '' }; }
  return values;
}

// One row per picked edge: { index, shown } with the radius that applies to it: its own, else the first radius (the kernel uses a single radius
// for every edge), else `fallback` (the class default).
export function edgeRadiusRows(at, radii, fallback = '') {
  const items = listItems(radii) || [], n = countPicks(at);
  return Array.from({ length: n }, (_, index) => ({ index, shown: items[index] ?? items[0] ?? fallback }));
}

// The radii text after one edge's box is changed: the list is made one per edge (the others keep what applied to them), so the kernel's rule of one
// radius per point, or a single one for all, always holds. An empty text puts back the shared radius for that edge.
export function setEdgeRadius(at, radii, index, text, fallback = '') {
  const n = countPicks(at), items = listItems(radii) || [];
  if (index < 0 || index >= n) return radii;
  const shared = items[0] ?? fallback;
  const next = Array.from({ length: n }, (_, at) => items.length > 1 ? items[at] ?? shared : shared);
  next[index] = String(text ?? '').trim() || shared;
  if (next.some(item => !item)) return radii;
  return next.every(item => item === next[0]) ? listText([next[0]]) : listText(next);   // all the same: written once, for every edge
}

// The list kept in step with the picks: a pick taken out (Remove last, Clear) drops its radius, so the counts still match. A single radius stays.
export function fitRadii(at, radii) {
  const n = countPicks(at), items = listItems(radii);
  if (!items || items.length <= 1 || items.length === n) return radii;
  if (n <= 1) return listText([items[0]]);
  return items.length > n ? listText(items.slice(0, n)) : listText([...items, ...Array(n - items.length).fill(items[0])]);
}

// The callouts the 3D view draws beside each picked edge: { index, at (metres, model axes), label, value }.
export function edgeCallouts(at, radii, fallback = '') {
  const picks = parseDirectedPicks(at);
  if (!picks) return [];
  const rows = edgeRadiusRows(at, radii, fallback);
  return picks.map((pick, index) => ({ index, at: pick.point, label: `Edge ${index + 1}`, value: rows[index]?.shown || '' }));
}

// Editing a fillet (Audit PF-007, round 3): the Multiple radius tick switches the class in the edit panel too. The module being edited keeps its
// bindings as they are in the file (so only what changes is sent); the panel opens on the other class with the carried values, and OK sends the
// class with the edit (module.edit class), one undo step. Ticked back, the edit is the plain one again.
export function switchedEdit(editing, cls, values = {}) {
  const was = editing.replaces || editing.class;
  const next = { ...editing, class: cls, startValues: { ...values } };   // values: already carried by the panel's tick (carryRadius)
  if (cls === was) { delete next.replaces; } else next.replaces = was;
  return next;
}
// The class to send with module.edit: the new one when the tick switched it, else none.
export const editClassParam = editing => (editing?.replaces && editing.class !== editing.replaces ? { class: editing.class } : {});
