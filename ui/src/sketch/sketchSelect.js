// Pure helpers for selecting in the sketch editor: the box a drag draws, and the geometry that the solver's complaints are about. Kept apart from
// SketchEditor.jsx so they can be tested without a browser (ui/test-sketch-select.mjs).

// A drag on empty paper draws a box. Left to right it is a window: it takes what lies wholly inside. Right to left it is a crossing: it takes what
// the box touches. Both take every point inside the box. `edges` are { name }, `lineOf(edge)` gives the edge's polyline in sketch units and
// `toScreen` turns that into pixels. Returns { mode, points: [name], edges: [name] }.
export function marqueeHits(box, { points = [], edges = [], lineOf, toScreen }) {
  const left = Math.min(box.x0, box.x1), right = Math.max(box.x0, box.x1), top = Math.min(box.y0, box.y1), bottom = Math.max(box.y0, box.y1);
  const mode = box.x1 >= box.x0 ? 'window' : 'crossing';
  const inside = ([x, y]) => x >= left && x <= right && y >= top && y <= bottom;
  const hits = { mode, points: [], edges: [] };
  for (const point of points) if (inside(toScreen([point.u, point.v]))) hits.points.push(point.name);
  for (const edge of edges) {
    const line = lineOf(edge).map(toScreen);
    if (!line.length) continue;
    const take = mode === 'window' ? line.every(inside) : line.some(inside) || line.some((p, i) => i > 0 && segmentCrossesBox(line[i - 1], p, left, top, right, bottom));
    if (take) hits.edges.push(edge.name);
  }
  return hits;
}

// Whether the segment a-b crosses the box (Liang-Barsky clipping), also when both ends are outside it.
export function segmentCrossesBox(a, b, left, top, right, bottom) {
  let t0 = 0, t1 = 1;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  for (const [p, q] of [[-dx, a[0] - left], [dx, right - a[0]], [-dy, a[1] - top], [dy, bottom - a[1]]]) {
    if (p === 0) { if (q < 0) return false; continue; }
    const r = q / p;
    if (p < 0) { if (r > t1) return false; if (r > t0) t0 = r; }
    else { if (r < t0) return false; if (r < t1) t1 = r; }
  }
  return true;
}

// A box smaller than this many pixels is a click on empty paper, not a selection.
export const MARQUEE_MIN_PX = 4;
export const isMarquee = box => Math.abs(box.x1 - box.x0) >= MARQUEE_MIN_PX || Math.abs(box.y1 - box.y0) >= MARQUEE_MIN_PX;

// The selection after a box: with Shift (or Ctrl, Cmd) the box adds to what is selected, otherwise it replaces it. Keys are `p:name` and `e:name`.
// With `invert` (Ctrl held on the press) what the box takes is flipped: selected things leave the selection, the others join it.
// What the keys held on the press mean for a box: Shift adds, Ctrl (or Cmd) alone inverts, both together add.
// (The click path folds Ctrl into "shift", which made a Ctrl box always additive and never invert; checked in a browser 2026-11-20.)
export function boxModes(event) {
  const shift = Boolean(event.shiftKey), ctrl = Boolean(event.ctrlKey || event.metaKey);
  return { additive: shift, invert: ctrl && !shift };
}
export function selectionAfterBox(current, hits, additive, invert = false) {
  const next = new Set(additive || invert ? current : []);
  if (invert) { for (const key of [...hits.points.map(n => `p:${n}`), ...hits.edges.map(n => `e:${n}`)]) { if (next.has(key)) next.delete(key); else next.add(key); } return next; }
  hits.points.forEach(name => next.add(`p:${name}`));
  hits.edges.forEach(name => next.add(`e:${name}`));
  return next;
}

// The points and edges that the solver's complaints are about: the names written in the rules that repeat the others (`redundant`) and in the rules that
// cannot all be met (`failed`: each starts with the rule's own text). `known` is the set of names the sketch has. These are drawn as in conflict.
export function conflictNames(texts, known) {
  const names = new Set();
  for (const text of texts || []) {
    for (const word of String(text).split(/[^A-Za-z0-9_]+/).slice(1)) if (known.has(word)) names.add(word);
  }
  return names;
}

// ---- Select All, Invert Selection and Previous Selection (SolidWorks Help: Select, Invert Selection, Previous Selection).
// Every pickable thing of the sketch as selection keys (`p:name`, `e:name`). The origin point is left out: it cannot be moved or deleted, so a Delete after Select All
// must not trip on it. `points` and `edges` are rows { name }.
export function allKeys(points = [], edges = [], origin = 'O') {
  return new Set([...points.filter(point => point.name !== origin).map(point => `p:${point.name}`), ...edges.map(edge => `e:${edge.name}`)]);
}
// What is not selected now, of `all`: the selection flipped.
export function invertKeys(all, current) {
  const next = new Set();
  for (const key of all) if (!current.has(key)) next.add(key);
  return next;
}
// The last non-empty selection, kept when a selection is left so Previous Selection can bring it back. `memory` is what is kept so far (or null), `before` the
// selection being left, `after` the one it becomes. Returns what to remember: `before` when it is non-empty and differs from `after`, else `memory`.
export function rememberSelection(memory, before, after) {
  if (!before || !before.size) return memory;
  if (after && before.size === after.size && [...before].every(key => after.has(key))) return memory;
  return new Set(before);
}
