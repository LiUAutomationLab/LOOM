// The 3D sketch editor's model (SC289): the statements of a Sketch3D module, read into points and edges and written back.
//   point NAME X Y Z      metres, or a number with its unit straight after it (20mm)
//   line NAME P Q         straight from P to Q
//   arc NAME P M Q        the circular arc from P through M to Q
//   spline NAME P1 ... Pn a smooth curve through the points
// Sizes, relations, rounded corners and places on a part: sketch3dRules.js.
// Statements the editor cannot read are kept as they were (`raw`), so nothing typed by hand is lost. Positions are model metres.
import { evalDimension, lengthOf } from '../sketch/sketchModel.js';
import { joined3D, placeOfPick, placed, readRule, withoutRules, writeRule } from './sketch3dRules.js';
import { mtLength } from '../format.js';

export const EDGE_KINDS = ['line', 'arc', 'spline'];

// `lists`: what the module holds beside the statements, as text: { dims, angles, references, picks } and the model's parameters (for #0 in a point).
export function readSketch3D(entities = [], { parameters = [], ...lists } = {}) {
  const items = [], place = word => /^#\d+$/.test(word) ? evalDimension((lists.dims || [])[Number(word.slice(1))], parameters) : word.startsWith('#') ? 0 : lengthOf(word);      // #0*0.5: the solver says where
  for (const text of Array.isArray(entities) ? entities : []) {
    const t = String(text ?? '').trim().split(/\s+/);
    if (!t[0]) continue;
    let item = null;
    if (t[0] === 'point' && (t.length === 5 || (t.length === 6 && t[5] === 'fixed') || (t.length === 7 && ['X', 'Y', 'Z', 'XY', 'XZ', 'YZ'].includes(t[5])))) {
      const at = t.slice(2, 5).map(place), words = t.slice(2, 5).map(word => word.includes('#') ? word : null);
      if (at.every(Number.isFinite)) item = { t: 'point', name: t[1], at, ...(words.some(Boolean) ? { words } : {}), ...(t.length === 6 ? { fixed: true } : {}), ...(t.length === 7 ? { direction: t[5], anchor: t[6] } : {}) };
    }
    else if (t[0] === 'line' && t.length === 4) item = { t: 'line', name: t[1], refs: t.slice(2) };
    else if (t[0] === 'arc' && t.length === 5) item = { t: 'arc', name: t[1], refs: t.slice(2) };
    else if (t[0] === 'spline' && t.length >= 4) item = { t: 'spline', name: t[1], refs: t.slice(2) };
    else item = readRule(t);
    if (item?.corner) item.at = placeOfPick((lists.picks || [])[item.corner.pick]) || item.at;      // until the solver says where that corner is now
    items.push(item || { t: 'raw', text: String(text).trim() });
  }
  return resolvePoints({ ...lists, items });
}

// A rule inherits the coordinates normal to its axis or plane from an earlier point.
// Re-evaluate in declaration order so moving one anchor also moves its dependents.
function resolvePoints(model) {
  const known = new Map([['@origin', [0, 0, 0]], ['O', [0, 0, 0]]]);
  const items = model.items.map(item => {
    if (item.t !== 'point') return item;
    const anchor = known.get(item.anchor);
    const at = anchor && item.direction ? item.at.map((value, axis) => item.direction.includes('XYZ'[axis]) ? value : anchor[axis]) : item.at;
    known.set(item.name, at);
    return at === item.at ? item : { ...item, at };
  });
  return { ...model, items };
}
export function setPointRule(model, name, direction, anchor) {
  return resolvePoints({ ...model, items: model.items.map(item => item.t === 'point' && item.name === name ? { ...item, direction, anchor } : item) });
}

// Millimetres with the unit, at most four decimals: what the editor writes (the kernel reads `12.5mm`).
export const mmText = metres => mtLength(metres, 4);      // the one MT writer (format.js, audit X-001)
export function writeItem3D(item) {
  if (item.t === 'point' && !placed(item)) return `point ${item.name} ${item.at.map((value, axis) => item.words?.[axis] || mmText(value)).join(' ')}${item.fixed ? ' fixed' : ''}${item.direction ? ` ${item.direction} ${item.anchor}` : ''}`;
  if (EDGE_KINDS.includes(item.t)) return `${item.t} ${item.name} ${item.refs.join(' ')}`;
  return item.t === 'raw' ? item.text : writeRule(item);
}
export const writeSketch3D = model => model.items.map(writeItem3D);

export const points3D = model => model.items.filter(item => item.t === 'point');
export const edges3D = model => model.items.filter(item => EDGE_KINDS.includes(item.t));
const ORIGIN = { t: 'origin', name: 'O', at: [0, 0, 0] };      // a line may start at O, as in a 2D sketch
export const pointNamed = (model, name) => model.items.find(item => item.t === 'point' && item.name === name) || (name === 'O' || name === '@origin' ? ORIGIN : null);

export function freshName3D(model, prefix) {
  const taken = new Set([...model.items.map(item => item.name || (item.t === 'raw' && item.text.split(/\s+/)[1])), 'O', 'X', 'Y', 'Z', 'XY', 'XZ', 'YZ'].filter(Boolean));
  let n = 1;
  while (taken.has(`${prefix}${n}`)) n += 1;
  return `${prefix}${n}`;
}
export function addPoint3D(model, at) {
  const name = freshName3D(model, 'p');
  return [{ ...model, items: [...model.items, { t: 'point', name, at: [...at] }] }, name];
}
export function addEdge3D(model, t, refs) {
  const name = freshName3D(model, { line: 'l', arc: 'k', spline: 's' }[t] || 'e');
  return [{ ...model, items: [...model.items, { t, name, refs: [...refs] }] }, name];
}
export const movePoint3D = (model, name, at) => resolvePoints({ ...model, items: model.items.map(item => item.t === 'point' && item.name === name ? { ...item, at: [...at] } : item) });

// Remove points and edges by name. An edge that loses one of its points goes too; a point no edge uses any more stays (it may be wanted).
export function remove3D(model, names) {
  const gone = new Set(names);
  for (const item of model.items) if (EDGE_KINDS.includes(item.t) && item.refs.some(ref => gone.has(ref))) gone.add(item.name);
  return { ...model, items: withoutRules(model.items.filter(item => !gone.has(item.name)), gone)
    .map(item => item.direction && gone.has(item.anchor) ? { ...item, direction: null, anchor: null } : item) };
}

// Where the path ends now, so a line or arc can carry on from there: the last point of the last edge (or nothing).
export function pathEnd(model) {
  const edges = edges3D(model);
  return edges.length ? edges[edges.length - 1].refs.at(-1) : null;
}

// What the kernel will refuse, in words, before OK is pressed: unknown points, a path that breaks, no edge at all.
export function sketch3DProblems(model) {
  const problems = [], known = new Set([...points3D(model).map(item => item.name), 'O', '@origin']), edges = edges3D(model), joined = joined3D(model);
  const raw = model.items.filter(item => item.t === 'raw');
  const anchors = new Set(['@origin', 'O']);
  for (const point of points3D(model)) {
    if (point.direction && !anchors.has(point.anchor)) problems.push(`${point.name} needs an earlier reference point for its relationship.`);
    anchors.add(point.name);
  }
  if (raw.length) problems.push(`${raw.length} statement${raw.length === 1 ? '' : 's'} the editor cannot read (kept as typed): ${raw[0].text}`);
  for (const edge of edges) {
    const missing = edge.refs.filter(ref => !known.has(ref));
    if (missing.length) problems.push(`${edge.name} uses ${missing.join(', ')}, which ${missing.length === 1 ? 'is not a point' : 'are not points'}`);
  }
  if (!edges.length) problems.push('Draw at least one line, arc or spline.');
  const ends = new Map();   // the path must join end to end: each new edge starts or ends at a point the path so far already has an end at
  edges.forEach((edge, index) => {
    const first = joined(edge.refs[0]), last = joined(edge.refs.at(-1));
    if (index > 0 && !ends.has(first) && !ends.has(last) && !sameSpot(model, ends, first) && !sameSpot(model, ends, last)) problems.push(`${edge.name} does not join the path drawn before it`);
    ends.set(first, true); ends.set(last, true);
  });
  return problems;
}
const sameSpot = (model, ends, name) => { const at = pointNamed(model, name)?.at; return Boolean(at) && [...ends.keys()].some(other => { const p = pointNamed(model, other)?.at; return p && Math.hypot(p[0] - at[0], p[1] - at[1], p[2] - at[2]) < 1e-9; }); };

// ---------------------------------------------------------------- geometry for drawing (model metres)
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], scale = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = a => Math.hypot(a[0], a[1], a[2]);

// The circle through three points in space: { centre, radius, normal } or null when they are in line.
export function circleThrough3D(a, b, c) {
  const ab = sub(b, a), ac = sub(c, a), n = cross(ab, ac), n2 = dot(n, n);
  if (n2 < 1e-24) return null;
  const centre = add(a, scale(add(scale(cross(n, ab), dot(ac, ac)), scale(cross(ac, n), dot(ab, ab))), 1 / (2 * n2)));
  return { centre, radius: norm(sub(a, centre)), normal: scale(n, 1 / Math.sqrt(n2)) };
}
// Points along the arc from a through m to c (the kernel's GC_MakeArcOfCircle). In line: the straight a-c.
export function arcPoints3D(a, m, c, steps = 48) {
  const circle = circleThrough3D(a, m, c);
  if (!circle) return [a, c];
  const { centre, normal } = circle, x = sub(a, centre), r = norm(x), ux = scale(x, 1 / r), uy = cross(normal, ux);
  const angle = p => { const d = sub(p, centre); let t = Math.atan2(dot(d, uy), dot(d, ux)); if (t < 0) t += 2 * Math.PI; return t; };
  const end = angle(c), sweep = end > 1e-12 ? end : 2 * Math.PI;   // normal = ab x ac: from a, m comes before c going this way round
  return Array.from({ length: steps + 1 }, (_, i) => { const t = sweep * i / steps; return add(centre, add(scale(ux, r * Math.cos(t)), scale(uy, r * Math.sin(t)))); });
}
// A smooth curve through the points (centripetal Catmull-Rom: close to the kernel's interpolating spline, for drawing).
export function splinePoints3D(points, perSpan = 16) {
  if (points.length < 3) return points.map(p => [...p]);
  const out = [points[0]], P = [points[0], ...points, points.at(-1)];
  for (let i = 1; i < P.length - 2; i++) {
    const [p0, p1, p2, p3] = [P[i - 1], P[i], P[i + 1], P[i + 2]];
    const knot = (a, b) => Math.max(Math.sqrt(norm(sub(b, a))), 1e-9);
    const t0 = 0, t1 = t0 + knot(p0, p1), t2 = t1 + knot(p1, p2), t3 = t2 + knot(p2, p3);
    for (let s = 1; s <= perSpan; s++) {
      const t = t1 + (t2 - t1) * s / perSpan, lerp = (a, b, ta, tb) => ta === tb ? a : add(scale(a, (tb - t) / (tb - ta)), scale(b, (t - ta) / (tb - ta)));
      const a1 = lerp(p0, p1, t0, t1), a2 = lerp(p1, p2, t1, t2), a3 = lerp(p2, p3, t2, t3);
      const b1 = lerp(a1, a2, t0, t2), b2 = lerp(a2, a3, t1, t3);
      out.push(lerp(b1, b2, t1, t2));
    }
  }
  return out;
}
// Each edge as a polyline of model points: [{ name, kind, points }]. Edges with a missing point are left out.
export function edgePolylines3D(model) {
  const out = [];
  for (const edge of edges3D(model)) {
    const at = edge.refs.map(ref => pointNamed(model, ref)?.at);
    if (at.some(p => !p)) continue;
    out.push({ name: edge.name, kind: edge.t, points: edge.t === 'arc' ? arcPoints3D(at[0], at[1], at[2]) : edge.t === 'spline' ? splinePoints3D(at) : at });
  }
  return out;
}

// ---------------------------------------------------------------- placing points
// The point on the line through `anchor` along unit `axis` nearest to the ray (origin, direction): an axis-locked move follows the mouse along it.
export function nearestOnAxis(anchor, axis, origin, direction) {
  const w = sub(anchor, origin), a = dot(axis, axis), b = dot(axis, direction), c = dot(direction, direction), d = dot(axis, w), e = dot(direction, w);
  const denominator = a * c - b * b;
  if (Math.abs(denominator) < 1e-12) return [...anchor];   // looking straight along the axis: it cannot move this way
  const s = (b * e - c * d) / denominator;
  return add(anchor, scale(axis, s));
}
// Where a ray meets the plane through `origin` with `normal`, or null when it runs along the plane (or the plane is behind).
export function rayOnPlane(rayOrigin, direction, origin, normal) {
  const d = dot(direction, normal);
  if (Math.abs(d) < 1e-9) return null;
  const t = dot(sub(origin, rayOrigin), normal) / d;
  return t < 0 ? null : add(rayOrigin, scale(direction, t));
}
export const AXES = { x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] };
export const WORK_PLANES = { XY: [0, 0, 1], XZ: [0, 1, 0], YZ: [1, 0, 0] };
// The best snap among the candidates in screen pixels: a sketch point, then a joint origin, a body corner, a point on an edge, a face, the work plane.
// `seen(row)`: whether a part is not in front of it (what is hidden is never taken). `far(row)`: how far from the eye; of several of one kind the one
// nearest the eye is taken, and among those about as near (`step`) the one nearest the mouse.
const RANK = { point: 0, origin: 1, vertex: 2, midpoint: 3, edge: 4, face: 5, plane: 6 }, TRIED = 24;
export function bestSnap(candidates = [], reach = 10, { seen = () => true, far = null, step = 0 } = {}) {
  const near = candidates.filter(row => row && row.at && (row.kind === 'face' || row.kind === 'plane' || row.px <= reach)).sort((a, b) => RANK[a.kind] - RANK[b.kind] || (a.px ?? 0) - (b.px ?? 0));
  for (const kind of Object.keys(RANK)) {
    const own = near.filter(row => row.kind === kind), open = kind === 'face' || kind === 'plane' ? own : own.slice(0, TRIED).filter(seen);
    if (!open.length) continue;
    if (!far || open.length < 2) return open[0];
    const eye = open.map(far), least = Math.min(...eye);
    return open.find((_, index) => eye[index] <= least + step);
  }
  return null;
}
