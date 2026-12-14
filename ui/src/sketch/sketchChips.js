// Rule marks on a small shape gathered into one chip ("T4 =2 H"): a small slot carried seven marks and two values on top of it (sketch
// passes 2 and 6, and again 2026-11-25; the user picked this over hiding the marks). A click on the chip selects its rules and lists them, so
// each one can still be picked and deleted on its own. Marks that carry a value (a fillet's R, a chamfer, an offset, an angle) stay as they were.
import { edgesOf, pointAt } from './sketchModel.js';

const endsOf = edge => edge.t === 'spline' ? edge.points || [] : (edge.t === 'circle' || edge.t === 'ellipse') ? [edge.c] : edge.t === 'arc' ? [edge.c, edge.a, edge.b] : [edge.a, edge.b];

// The shapes of a sketch: edges joined by a shared point are one shape. Map from every edge and point name to its shape's id, and each
// shape's spots [u, v] (its points and its circles' extremes).
export function shapesOf(model) {
  const parent = new Map(), find = name => { while (parent.get(name) !== name) name = parent.get(name); return name; };
  const join = (a, b) => { for (const n of [a, b]) if (!parent.has(n)) parent.set(n, n); const ra = find(a), rb = find(b); if (ra !== rb) parent.set(rb, ra); };
  for (const edge of edgesOf(model)) { if (!parent.has(edge.name)) parent.set(edge.name, edge.name); for (const end of endsOf(edge).filter(Boolean)) join(edge.name, end); }
  const shapeOf = new Map(), points = new Map(), add = (root, spot) => points.set(root, [...(points.get(root) || []), spot]);
  for (const name of parent.keys()) {
    const root = find(name), p = pointAt(model, name); shapeOf.set(name, root);
    if (p) add(root, [p.u, p.v]);
  }
  for (const edge of edgesOf(model)) {      // a circle's size, not only its centre
    const c = pointAt(model, edge.c), r = edge.t === 'circle' ? edge.r : edge.t === 'ellipse' ? Math.max(edge.rx || 0, edge.ry || 0) : 0;
    if (c && r > 0) for (const [du, dv] of [[r, 0], [-r, 0], [0, r], [0, -r]]) add(shapeOf.get(edge.name), [c.u + du, c.v + dv]);
  }
  return { shapeOf, points };
}

// The chip's text: each mark once, with how many times it shows when more than once, in the order they come ("T4 =2 H").
export function chipText(marks) {
  const counts = new Map();
  for (const mark of marks) counts.set(mark, (counts.get(mark) || 0) + 1);
  return [...counts].map(([mark, n]) => n > 1 ? `${mark}${n}` : mark).join(' ');
}

// Which shapes get a chip: those with at least `least` plain marks whose box on screen is under `small` px along its long side (a slot
// drawn 110 x 34 px). Not thin ones as such: a long level line is 0 px high, and its marks have its whole length to sit along. `owners` lists the owner name of each plain mark; `screenOf` maps a sketch spot [u, v] to [x, y] on screen.
export const CHIP = { least: 3, small: 120 };
export function chippedShapes(model, owners, screenOf, limits = CHIP) {
  const { shapeOf, points } = shapesOf(model), counts = new Map();
  for (const owner of owners) { const shape = shapeOf.get(owner); if (shape) counts.set(shape, (counts.get(shape) || 0) + 1); }
  const chipped = new Map();
  for (const [shape, n] of counts) {
    if (n < limits.least) continue;
    const spots = (points.get(shape) || []).map(screenOf).filter(Boolean);
    if (!spots.length) continue;
    const xs = spots.map(p => p[0]), ys = spots.map(p => p[1]);
    const w = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys);
    if (Math.max(w, h) < limits.small) chipped.set(shape, { left: Math.min(...xs), right: Math.max(...xs), top: Math.min(...ys), bottom: Math.max(...ys) });
  }
  return { shapeOf, chipped };
}
