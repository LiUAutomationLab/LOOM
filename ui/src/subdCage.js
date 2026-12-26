// The SubD cage as numbers the 3D view can draw and move (surfacing gap 10): read from a SubDSolid step's own text, changed by dragging,
// a loop put in or a crease, and written back as the same step's text. No React, no three.js: SubDCagePanel and subdCageLayer use it.

const UNIT = { mm: 0.001, cm: 0.01, m: 1, in: 0.0254 };
export const MIRROR_AXIS = { YZ: 0, XZ: 1, XY: 2 };
const ON_PLANE = 1e-9;

function splitTop(text) {   // the items of a list or of a call's arguments, split on the commas that are not inside brackets
  const parts = []; let depth = 0, start = 0;
  for (let i = 0; i < text.length; i += 1) {
    const c = text[i];
    if ('([{'.includes(c)) depth += 1;
    else if (')]}'.includes(c)) depth -= 1;
    else if (c === ',' && depth === 0) { parts.push(text.slice(start, i)); start = i + 1; }
  }
  const last = text.slice(start);
  if (last.trim()) parts.push(last);
  return parts.map(part => part.trim());
}

function listItems(text) {
  const body = String(text ?? '').trim();
  if (!body) return [];
  if (!body.startsWith('[') || !body.endsWith(']')) return null;
  return splitTop(body.slice(1, -1));
}

function length(text) {   // "12.5 mm" (or a plain number, in metres) as metres; null when it is an expression
  const found = /^(-?\d*\.?\d+(?:e[-+]?\d+)?)\s*(mm|cm|m|in)?$/i.exec(text.trim());
  return found ? Number(found[1]) * UNIT[(found[2] || 'm').toLowerCase()] : null;
}

/** The cage of one SubDSolid step, from its bindings' text: points (metres), quads, crease pairs, their weights, mirror and levels.
 * editable is false, with the reason, when the points are not plain Pick(x mm, y mm, z mm) values a drag can change. */
export function cageOf(module) {
  const bindings = module?.bindings || {}, why = text => ({ name: module?.name, editable: false, reason: text });
  const rawPoints = listItems(bindings.points);
  if (!rawPoints?.length) return why('Its points are not a list written in the step: give them as [Pick(x mm, y mm, z mm), …] to drag them.');
  const points = [];
  for (const item of rawPoints) {
    const call = /^Pick\s*\((.*)\)$/s.exec(item);
    const xyz = call ? splitTop(call[1]).map(length) : [];
    if (xyz.length !== 3 || xyz.some(value => value == null)) return why(`The point ${item} is worked out, not typed: only Pick(x mm, y mm, z mm) points can be dragged.`);
    points.push(xyz);
  }
  const ints = key => (listItems(bindings[key]) || []).map(Number);
  const flat = ints('faces');
  if (!flat.length || flat.length % 4 || flat.some(v => !Number.isInteger(v) || v < 0 || v >= points.length)) return why('Its faces are not four point numbers for each quad.');
  const pairs = ints('creases'), weights = (listItems(bindings.weights) || []).map(Number);
  const mirror = String(bindings.mirror || '').replace(/"/g, '').trim().toUpperCase();
  return {
    name: module.name, editable: true, points, quads: Array.from({ length: flat.length / 4 }, (_, i) => flat.slice(4 * i, 4 * i + 4)),
    creases: Array.from({ length: Math.floor(pairs.length / 2) }, (_, i) => [pairs[2 * i], pairs[2 * i + 1]]),
    weights: weights.length ? weights : null, mirror: MIRROR_AXIS[mirror] === undefined ? '' : mirror, levels: Number(bindings.levels) || 2,
    written: ['creases', 'weights', 'mirror'].filter(key => key in bindings),   // the inputs the step already writes: kept, even when emptied
  };
}

const mmText = metres => `${Number((metres * 1000).toFixed(3))} mm`;

/** The bindings that write a cage back into its step: points always, faces, creases, weights and mirror as they are. */
export function cageBindings(cage) {
  const out = {
    points: `[${cage.points.map(p => `Pick(${p.map(mmText).join(', ')})`).join(', ')}]`,
    faces: `[${cage.quads.flat().join(', ')}]`,
  };
  const had = new Set(cage.written || []), soft = cage.weights && cage.weights.some(w => w !== 1);
  if (cage.creases.length || had.has('creases')) out.creases = `[${cage.creases.flat().join(', ')}]`;
  if (soft || had.has('weights')) out.weights = soft ? `[${cage.weights.map(w => Number(w.toFixed(3))).join(', ')}]` : '[]';
  if (cage.mirror || had.has('mirror')) out.mirror = `"${cage.mirror || ''}"`;
  return out;
}

const edgeKey = (a, b) => (a < b ? `${a},${b}` : `${b},${a}`);

/** The cage's edges, each once: [a, b, crease weight (0: none)]. */
export function cageEdges(cage) {
  const weightOf = new Map(cage.creases.map(([a, b], i) => [edgeKey(a, b), cage.weights?.[i] ?? 1]));
  const seen = new Map();
  for (const q of cage.quads) for (let k = 0; k < 4; k += 1) {
    const a = q[k], b = q[(k + 1) % 4], key = edgeKey(a, b);
    if (!seen.has(key)) seen.set(key, [Math.min(a, b), Math.max(a, b), weightOf.get(key) || 0]);
  }
  return [...seen.values()];
}

/** The mirrored half, for drawing: the twin of each point off the plane (index → point), and the turned-round quads. */
export function mirrorTwin(cage) {
  const axis = MIRROR_AXIS[cage.mirror];
  if (axis === undefined) return null;
  const twins = cage.points.map(p => (Math.abs(p[axis]) <= ON_PLANE ? p : p.map((c, i) => (i === axis ? -c : c))));
  return { points: twins, quads: cage.quads.map(q => [...q].reverse()) };
}

/** The points moved by `delta` (metres); with a mirror, a point on the plane stays on it. */
export function movePoints(cage, indices, delta) {
  const axis = MIRROR_AXIS[cage.mirror], chosen = new Set(indices);
  return { ...cage, points: cage.points.map((p, i) => (!chosen.has(i) ? p : p.map((c, k) => (k === axis && Math.abs(p[axis]) <= ON_PLANE ? 0 : c + delta[k])))) };
}

/** The quads crossed by the loop through edge a-b: each { quad index, k } where the ring enters across corners k, k+1 and leaves across k+2, k+3. */
export function edgeRing(quads, a, b) {
  const byEdge = new Map();
  quads.forEach((q, f) => { for (let k = 0; k < 4; k += 1) { const key = edgeKey(q[k], q[(k + 1) % 4]); byEdge.set(key, [...(byEdge.get(key) || []), f]); } });
  const ring = [], visited = new Set();
  const walk = (f, enter) => {
    while (f != null && !visited.has(f)) {
      const q = quads[f], k = q.findIndex((v, i) => edgeKey(v, q[(i + 1) % 4]) === enter);
      if (k < 0) return;
      visited.add(f); ring.push({ quad: f, k });
      const out = edgeKey(q[(k + 2) % 4], q[(k + 3) % 4]);
      f = (byEdge.get(out) || []).find(other => other !== f); enter = out;
    }
  };
  const start = byEdge.get(edgeKey(a, b)) || [];
  walk(start[0], edgeKey(a, b));
  if (start[1] != null) walk(start[1], edgeKey(a, b));
  return ring;
}

/** A loop of edges put in across the ring of quads through edge a-b, half way along each edge it crosses (Insert loop). */
export function insertLoop(cage, a, b) {
  const ring = edgeRing(cage.quads, a, b);
  if (!ring.length) return cage;
  const points = cage.points.map(p => [...p]), middle = new Map();
  const mid = (p, q) => {
    const key = edgeKey(p, q);
    if (!middle.has(key)) { middle.set(key, points.length); points.push(points[p].map((c, i) => (c + points[q][i]) / 2)); }
    return middle.get(key);
  };
  const split = new Map();
  for (const { quad, k } of ring) {
    const q = cage.quads[quad], [v0, v1, v2, v3] = [0, 1, 2, 3].map(i => q[(k + i) % 4]);
    const m1 = mid(v0, v1), m2 = mid(v2, v3);
    split.set(quad, [[v0, m1, m2, v3], [m1, v1, v2, m2]]);
  }
  const quads = cage.quads.flatMap((q, f) => split.get(f) || [q]);
  const creases = [], weights = [];
  cage.creases.forEach(([p, q], i) => {
    const w = cage.weights?.[i] ?? 1, m = middle.get(edgeKey(p, q));
    if (m == null) { creases.push([p, q]); weights.push(w); } else { creases.push([p, m], [m, q]); weights.push(w, w); }
  });
  return { ...cage, points, quads, creases, weights: cage.weights ? weights : null };
}

/** The edge a-b creased: weight 0 (none) to 1 (sharp). A weight of 0 takes the crease off. */
export function setCrease(cage, a, b, weight) {
  const key = edgeKey(a, b), creases = [], weights = [];
  cage.creases.forEach(([p, q], i) => { if (edgeKey(p, q) !== key) { creases.push([p, q]); weights.push(cage.weights?.[i] ?? 1); } });
  if (weight > 0) { creases.push([Math.min(a, b), Math.max(a, b)]); weights.push(Math.min(1, weight)); }
  return { ...cage, creases, weights: weights.some(w => w !== 1) ? weights : null };
}

/** The open edges of a cage (on one quad only). */
export function openEdges(cage) {
  const count = new Map();
  for (const q of cage.quads) for (let k = 0; k < 4; k += 1) { const key = edgeKey(q[k], q[(k + 1) % 4]); count.set(key, (count.get(key) || 0) + 1); }
  return [...count].filter(([, n]) => n === 1).map(([key]) => key.split(',').map(Number));
}

/** Mirror across a plane: an open half (open only along that plane) just gets the mirror; a whole cage keeps the half on the + side, which
 * needs a row of points on the plane (Insert loop there first). Returns { cage } or { problem }. */
export function mirrored(cage, plane) {
  if (!plane) return { cage: { ...cage, mirror: '' } };
  const axis = MIRROR_AXIS[plane];
  let next = cage;
  if (!openEdges(cage).length) {
    const keep = cage.quads.map(q => q.every(v => cage.points[v][axis] >= -ON_PLANE));
    if (!keep.some(Boolean) || keep.every(Boolean)) return { problem: `The cage has no side to keep across the ${plane} plane.` };
    const used = [...new Set(cage.quads.filter((_, f) => keep[f]).flat())].sort((x, y) => x - y), index = new Map(used.map((v, i) => [v, i]));
    const creases = [], weights = [];
    cage.creases.forEach(([p, q], i) => { if (index.has(p) && index.has(q)) { creases.push([index.get(p), index.get(q)]); weights.push(cage.weights?.[i] ?? 1); } });
    next = { ...cage, points: used.map(v => cage.points[v]), quads: cage.quads.filter((_, f) => keep[f]).map(q => q.map(v => index.get(v))), creases, weights: cage.weights ? weights : null };
  }
  const off = openEdges(next).filter(([p, q]) => Math.abs(next.points[p][axis]) > 1e-7 || Math.abs(next.points[q][axis]) > 1e-7);
  if (off.length) return { problem: `The cage is not cut along the ${plane} plane: put a loop of points on it first (Insert loop on an edge that crosses it, then drag that loop onto the plane).` };
  return { cage: { ...next, points: next.points.map(p => p.map((c, i) => (i === axis && Math.abs(c) <= 1e-7 ? 0 : c))), mirror: plane } };
}

/** A box cage centred on the origin (sizes in metres): 8 points, 6 quads facing out, as box_cage in geometry_subd.py. */
export function boxCage(dx, dy, dz) {
  const [x, y, z] = [dx / 2, dy / 2, dz / 2];
  return { editable: true, points: [[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]],
    quads: [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], creases: [], weights: null, mirror: '', levels: 2 };
}

// ---------------------------------------------------------------- control-point patches (surfacing gap 16)
/** The grid of a ControlPointSurface step as a cage the 3D view can draw and drag: its quads join neighbouring points; grid { rows, columns }. */
export function gridOf(module) {
  const bindings = module?.bindings || {}, columns = Number(String(bindings.columns ?? '4').trim()) || 4;
  const read = cageOf({ name: module?.name, bindings: { points: bindings.points, faces: '[0, 0, 0, 0]' } });
  if (!read.editable) return read;
  const rows = read.points.length / columns;
  if (!Number.isInteger(rows) || rows < 2 || columns < 2) return { name: module?.name, editable: false, reason: `Its ${read.points.length} points do not make rows of ${columns}.` };
  const quads = [];
  for (let r = 0; r + 1 < rows; r += 1) for (let c = 0; c + 1 < columns; c += 1) quads.push([r * columns + c, r * columns + c + 1, (r + 1) * columns + c + 1, (r + 1) * columns + c]);
  return { ...read, quads, creases: [], weights: null, mirror: '', grid: { rows, columns } };
}

/** The bindings that write a patch's points back: only the points change. */
export function gridBindings(cage) {
  return { points: `[${cage.points.map(p => `Pick(${p.map(mmText).join(', ')})`).join(', ')}]` };
}

/** The whole row or column of the point (the first of `indices`). */
export function lineOf(cage, index, way) {
  const { rows, columns } = cage.grid, r = Math.floor(index / columns), c = index % columns;
  return way === 'row' ? Array.from({ length: columns }, (_, k) => r * columns + k) : Array.from({ length: rows }, (_, k) => k * columns + c);
}

/** The surface's way out at each control point, from its neighbours in the grid (model axes, unit length). */
export function gridNormals(cage) {
  const { rows, columns } = cage.grid, at = (r, c) => cage.points[Math.min(rows - 1, Math.max(0, r)) * columns + Math.min(columns - 1, Math.max(0, c))];
  return cage.points.map((_, i) => {
    const r = Math.floor(i / columns), c = i % columns;
    const down = at(r + 1, c).map((v, k) => v - at(r - 1, c)[k]), along = at(r, c + 1).map((v, k) => v - at(r, c - 1)[k]);
    const n = [down[1] * along[2] - down[2] * along[1], down[2] * along[0] - down[0] * along[2], down[0] * along[1] - down[1] * along[0]];
    const size = Math.hypot(...n);
    return size > 1e-12 ? n.map(v => v / size) : [0, 0, 1];
  });
}

/** A flat starting patch of 4 x 4 control points, 60 x 40 mm, centred on the origin. */
export function flatGrid(width = 0.06, depth = 0.04, count = 4) {
  const points = [];
  for (let r = 0; r < count; r += 1) for (let c = 0; c < count; c += 1) points.push([-width / 2 + width * c / (count - 1), -depth / 2 + depth * r / (count - 1), 0]);
  return { points };
}
