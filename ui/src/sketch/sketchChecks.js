import { segmentIntersection } from './sketchInput.js';
import { lengthNumber, lengthValue } from '../format.js';
import { outlineOf } from './sketchDimKinds.js';
import { edgesOf, isConstruction } from './sketchModel.js';

// Sketch checks that say where (S-k): an open contour (an end that nothing else meets), two shapes that overlap along a stretch, and two shapes that cross
// each other. Each finding is { kind: 'open' | 'overlap' | 'cross', at: [u, v], edges: [names], message }, in sketch units (metres) for `at`.
// Pure: ui/test-sketch-checks.mjs. `samples` is the solver's outline of each edge by name (optional: the drawn rows give straight and round outlines themselves).

// Where, in the document's units and decimals (Inspect, audit SK-007); without them millimetres to 2 decimals, as before.
const placeText = (at, display) => `${lengthNumber(at[0], display)}, ${lengthValue(at[1], display)}`;
const same = (p, q, tol) => Math.hypot(p[0] - q[0], p[1] - q[1]) <= tol;

export function sketchChecks(model, samples = {}, { tolerance = 1e-7, display = { units: 'mm', decimals: 2 } } = {}) {
  const where = at => placeText(at, display);
  const rows = edgesOf(model).filter(edge => edge.t !== 'axis' && !isConstruction(model, edge.name));
  const found = [];
  const outline = edge => (samples[edge.name]?.length > 1 ? samples[edge.name] : outlineOf(model, edge));
  const pieces = rows.map(edge => ({ edge, line: outline(edge) })).filter(row => row.line && row.line.length > 1);
  const span = Math.max(1e-9, ...pieces.flatMap(row => row.line.flat().map(Math.abs)));
  const tol = Math.max(tolerance, span * 1e-9);

  // open contour: an end point used by only one drawn shape (a circle has no ends; a closed spline's two ends meet)
  const uses = new Map();
  for (const { edge } of pieces) {
    const ends = edge.t === 'line' ? [edge.a, edge.b] : edge.t === 'arc' ? [edge.a, edge.b] : edge.t === 'spline' ? [edge.points[0], edge.points.at(-1)] : [];
    for (const name of ends) { if (!uses.has(name)) uses.set(name, new Set()); uses.get(name).add(edge.name); }
  }
  const held = new Set(model.items.filter(item => item.t === 'online' || item.t === 'midpoint').map(item => item.a));      // a point held on another shape is where this one meets it
  for (const [name, edges] of uses) {
    const point = model.items.find(item => item.t === 'point' && item.name === name);
    if (!point || edges.size > 1 || held.has(name)) continue;
    const onOther = pieces.some(({ edge, line }) => !edges.has(edge.name) && line.slice(1).some((q, i) => distanceToSegment([point.u, point.v], line[i], q) <= tol));
    if (!onOther) found.push({ kind: 'open', at: [point.u, point.v], edges: [...edges], message: `Open end at ${where([point.u, point.v])}: only ${[...edges][0]} reaches it, so the outline does not close here.` });
  }

  // crossings and overlaps, from the pieces of every pair of shapes
  for (let i = 0; i < pieces.length; i++) for (let j = i + 1; j < pieces.length; j++) {
    const one = pieces[i], two = pieces[j];
    let crossing = null, overlap = null;
    for (let s = 1; s < one.line.length && !(crossing && overlap); s++) for (let t = 1; t < two.line.length; t++) {
      const a = one.line[s - 1], b = one.line[s], c = two.line[t - 1], d = two.line[t];
      const lap = overlapOf(a, b, c, d, tol);
      if (lap && !overlap) { overlap = lap; continue; }
      const hit = segmentIntersection(a, b, c, d);
      if (hit && !crossing && !endsOf(one.line, tol).some(end => same(end, hit, tol)) && !endsOf(two.line, tol).some(end => same(end, hit, tol))) crossing = hit;
    }
    if (overlap) found.push({ kind: 'overlap', at: overlap, edges: [one.edge.name, two.edge.name], message: `${one.edge.name} and ${two.edge.name} overlap near ${where(overlap)}.` });
    else if (crossing) found.push({ kind: 'cross', at: crossing, edges: [one.edge.name, two.edge.name], message: `${one.edge.name} crosses ${two.edge.name} at ${where(crossing)}.` });
  }
  return found;
}

function distanceToSegment(p, a, b) {
  const dx = b[0] - a[0], dy = b[1] - a[1], len = dx * dx + dy * dy, t = len ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len)) : 0;
  return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy);
}
const endsOf = (line, tol) => (same(line[0], line.at(-1), tol) ? [] : [line[0], line.at(-1)]);

// Two segments on one line that share a stretch longer than `tol`: the middle of the shared stretch, else null.
function overlapOf(a, b, c, d, tol) {
  const r = [b[0] - a[0], b[1] - a[1]], length = Math.hypot(...r);
  if (length < tol) return null;
  const off = point => Math.abs((point[0] - a[0]) * r[1] - (point[1] - a[1]) * r[0]) / length;
  if (off(c) > tol || off(d) > tol) return null;
  const along = point => ((point[0] - a[0]) * r[0] + (point[1] - a[1]) * r[1]) / length;
  const low = Math.max(0, Math.min(along(c), along(d))), high = Math.min(length, Math.max(along(c), along(d)));
  if (high - low <= tol) return null;
  const mid = (low + high) / 2;
  return [a[0] + r[0] / length * mid, a[1] + r[1] / length * mid];
}
