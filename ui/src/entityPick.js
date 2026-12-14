// Picking faces, edges and corners in the 3D view: what a picked entity measures, how two of them relate, the faces tangent to a face, the edges round a face, and the
// pointer for each kind. Pure (positions are flat x, y, z lists, triangle indexes flat lists, lengths in metres), so it is tested without a browser (ui/test-entity-pick.mjs).
//
// The kernel sends no edge ids, only the triangles of each face (`face_ends`) and the drawn edge segments; so a face is exact (its triangles), and an edge is the chain of drawn
// segments that join smoothly (pickHighlight.edgeChain). Shapes are recognised from the points: a straight edge, a circle, any other curve.

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scale = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = a => Math.hypot(a[0], a[1], a[2]);
const unit = a => { const n = norm(a); return n > 0 ? scale(a, 1 / n) : [0, 0, 0]; };
const deg = radians => radians * 180 / Math.PI;
const at = (positions, i) => [positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]];
const vkey = (positions, i) => `${Math.round(positions[i * 3] * 1e6)},${Math.round(positions[i * 3 + 1] * 1e6)},${Math.round(positions[i * 3 + 2] * 1e6)}`;

// ---- faces ----------------------------------------------------------------------------------------------------------------------------------------------------------------

// What one face (the triangles [start, end) of the mesh) measures: its area, the outward normal when it is flat (null when curved), a point on it (the middle of its
// triangles, weighted by area), its box.
export function faceFacts(positions, index, range) {
  if (!range) return null;
  let area = 0, sum = [0, 0, 0], centroid = [0, 0, 0];
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity], normals = [];
  for (let t = range[0]; t < range[1]; t++) {
    const p = [0, 1, 2].map(k => at(positions, index ? index[t * 3 + k] : t * 3 + k));
    const n = cross(sub(p[1], p[0]), sub(p[2], p[0])), a = norm(n) / 2;
    if (!(a > 0)) continue;
    area += a; sum = add(sum, scale(n, 0.5)); normals.push([unit(n), a]);
    centroid = add(centroid, scale(add(add(p[0], p[1]), p[2]), a / 3));
    for (const q of p) for (let i = 0; i < 3; i++) { if (q[i] < min[i]) min[i] = q[i]; if (q[i] > max[i]) max[i] = q[i]; }
  }
  if (!(area > 0)) return null;
  const mean = unit(sum);
  const planar = normals.every(([n]) => dot(n, mean) > Math.cos(1 * Math.PI / 180));
  return { area, normal: planar ? mean : null, planar, centroid: scale(centroid, 1 / area), bounds: { min, max } };
}

// The faces a mesh is cut into, as the lists the others need: for each face, its boundary half-edges (used by one triangle of the face only) with the normal of the
// triangle beside each. Returns { faces: [{ start, end, boundary: Map(edgeKey -> { a, b, normal }) }], byEdge: Map(edgeKey -> face numbers) }.
export function faceTopology(positions, index, faceEnds) {
  const faces = [], byEdge = new Map();
  let start = 0;
  faceEnds.forEach((end, number) => {
    const counts = new Map();
    for (let t = start; t < end; t++) {
      const ids = [0, 1, 2].map(k => (index ? index[t * 3 + k] : t * 3 + k));
      const p = ids.map(i => at(positions, i)), n = unit(cross(sub(p[1], p[0]), sub(p[2], p[0])));
      for (let k = 0; k < 3; k++) {
        const a = vkey(positions, ids[k]), b = vkey(positions, ids[(k + 1) % 3]);
        if (a === b) continue;
        const name = a < b ? `${a}|${b}` : `${b}|${a}`, entry = counts.get(name);
        if (entry) entry.count++; else counts.set(name, { count: 1, a: p[k], b: p[(k + 1) % 3], normal: n });
      }
    }
    const boundary = new Map();
    for (const [name, entry] of counts) if (entry.count === 1) { boundary.set(name, entry); if (!byEdge.has(name)) byEdge.set(name, []); byEdge.get(name).push(number); }
    faces.push({ start, end, boundary });
    start = end;
  });
  return { faces, byEdge };
}

// The face numbers tangent to `seed` through a chain of smooth joins (the normals on the two sides of the shared edge differ by less than `tolerance` degrees; a facet of
// a tessellated curved face leans a few degrees from the true surface, so the default is generous). The seed comes first.
export function tangentFaces(topology, seed, tolerance = 12) {
  const { faces, byEdge } = topology, limit = Math.cos(tolerance * Math.PI / 180);
  if (!faces[seed]) return [];
  const chain = [seed], seen = new Set(chain), queue = [seed];
  while (queue.length) {
    const here = queue.pop();
    for (const [name, entry] of faces[here].boundary) {
      for (const other of byEdge.get(name) || []) {
        if (seen.has(other)) continue;
        const beside = faces[other].boundary.get(name);
        if (!beside || dot(entry.normal, beside.normal) < limit) continue;
        seen.add(other); chain.push(other); queue.push(other);
      }
    }
  }
  return chain;
}

// The outline of a face as segments [a, b] ([x, y, z] points): its boundary half-edges, in no particular order. Used to light and measure the edges round a face.
export function faceOutline(topology, face) {
  return topology.faces[face] ? [...topology.faces[face].boundary.values()].map(({ a, b }) => [a, b]) : [];
}

// The drawn edge segments (flat list, two points a segment) that lie on the outline of a face: the segment numbers of the loop round it. A segment counts when its middle
// is on a boundary half-edge of the face.
export function loopSegments(edgePositions, outline, tolerance = 1e-6) {
  const count = Math.floor(edgePositions.length / 6), found = [];
  for (let s = 0; s < count; s++) {
    const a = at(edgePositions, s * 2), b = at(edgePositions, s * 2 + 1), middle = scale(add(a, b), 0.5);
    if (outline.some(([p, q]) => distanceToSegment(middle, p, q) <= tolerance)) found.push(s);
  }
  return found;
}

// Select Loop from an edge (Audit PF-008, 2026-12-08): the drawn segments round the first face (in face order) whose outline the edge segment `seed` lies on,
// the loop a face pick's Loop gives for that face. [] when the edge bounds no face of the mesh.
export function edgeLoop(topology, edgePositions, seed, tolerance = 1e-6) {
  if (!(seed >= 0) || seed * 6 + 5 >= edgePositions.length) return [];
  const middle = scale(add(at(edgePositions, seed * 2), at(edgePositions, seed * 2 + 1)), 0.5);
  for (let face = 0; face < topology.faces.length; face++) {
    const outline = faceOutline(topology, face);
    if (outline.some(([p, q]) => distanceToSegment(middle, p, q) <= tolerance)) return loopSegments(edgePositions, outline, tolerance);
  }
  return [];
}

// ---- edges ----------------------------------------------------------------------------------------------------------------------------------------------------------------

// What an edge (the segment numbers `chain` of a segment list) measures: its length, shape, ends, middle, and for a circle its radius and centre.
export function edgeFacts(edgePositions, chain) {
  if (!chain?.length) return null;
  const segments = chain.map(s => [at(edgePositions, s * 2), at(edgePositions, s * 2 + 1)]);
  let length = 0;
  for (const [a, b] of segments) length += norm(sub(b, a));
  if (!(length > 0)) return null;
  // order the segments end to end so the ends of the edge and the points along it are known
  const points = orderPoints(segments);
  const closed = norm(sub(points[0], points[points.length - 1])) < length * 1e-6 + 1e-9;
  const start = points[0], end = points[points.length - 1];
  const direction = unit(sub(end, start));
  const straight = !closed && points.every(p => norm(cross(sub(p, start), direction)) <= length * 1e-4 + 1e-9);
  let shape = 'curve', radius = null, centre = null, normal = null;
  const circle = !straight ? fitCircle(points) : null;
  if (circle) { shape = 'circle'; radius = circle.radius; centre = circle.centre; normal = circle.normal; }
  else if (straight) shape = 'line';
  const middle = straight ? scale(add(start, end), 0.5) : (closed && centre ? centre : points[Math.floor(points.length / 2)]);
  return { length, shape, closed, start: closed ? null : start, end: closed ? null : end, direction: straight ? direction : null, middle, radius, centre, normal, points };
}

function orderPoints(segments) {
  if (segments.length === 1) return [segments[0][0], segments[0][1]];
  const close = (p, q) => norm(sub(p, q)) < 1e-9 + 1e-6 * (norm(sub(p, q)) + 1);
  const pool = segments.map(([a, b]) => [a, b]), key = p => `${Math.round(p[0] * 1e6)},${Math.round(p[1] * 1e6)},${Math.round(p[2] * 1e6)}`;
  const touch = new Map();
  pool.forEach((s, i) => s.forEach(p => { const k = key(p); if (!touch.has(k)) touch.set(k, []); touch.get(k).push(i); }));
  // start at an end (a point one segment touches) when there is one, else anywhere (a closed loop)
  let startSegment = 0, flip = false;
  for (let i = 0; i < pool.length; i++) for (let k = 0; k < 2; k++) if (touch.get(key(pool[i][k])).length === 1) { startSegment = i; flip = k === 1; i = pool.length; break; }
  const used = new Set([startSegment]), points = flip ? [pool[startSegment][1], pool[startSegment][0]] : [pool[startSegment][0], pool[startSegment][1]];
  for (;;) {
    const last = points[points.length - 1], next = (touch.get(key(last)) || []).find(i => !used.has(i));
    if (next === undefined) break;
    used.add(next);
    const [a, b] = pool[next];
    points.push(close(a, last) ? b : a);
  }
  // segments left over (a branch the chain took at a junction) are appended end to end so the length and points still cover them
  for (let i = 0; i < pool.length; i++) if (!used.has(i)) points.push(pool[i][0], pool[i][1]);
  return points;
}

// A circle through the points: they lie in one plane and keep one distance from a centre. Returns { radius, centre, normal } or null.
function fitCircle(points) {
  if (points.length < 4) return null;
  const n = points.length, first = points[0];
  let centre = [0, 0, 0];
  const body = points[n - 1] && norm(sub(points[0], points[n - 1])) < 1e-9 ? points.slice(0, n - 1) : points;
  for (const p of body) centre = add(centre, p);
  centre = scale(centre, 1 / body.length);
  // the plane: the normal from the point farthest from the first, then the one farthest from that line
  let normal = null;
  const far = body.reduce((best, p) => (norm(sub(p, first)) > norm(sub(best, first)) ? p : best), first), line = unit(sub(far, first));
  const off = body.reduce((best, p) => (norm(cross(sub(p, first), line)) > norm(cross(sub(best, first), line)) ? p : best), first);
  normal = unit(cross(line, sub(off, first)));
  if (!(norm(normal) > 0)) return null;
  const span = norm(sub(far, first));
  if (!body.every(p => Math.abs(dot(sub(p, first), normal)) <= span * 0.01)) return null;
  // a partial arc: the mean of the points is not the centre; solve for it in the plane from three well-spaced points
  const c = circumcentre(first, off, far);
  if (!c) return null;
  const radius = norm(sub(first, c));
  if (!body.every(p => Math.abs(norm(sub(p, c)) - radius) <= radius * 0.02 + 1e-9)) return null;
  return { radius, centre: c, normal };
}

function circumcentre(a, b, c) {
  const ab = sub(b, a), ac = sub(c, a), n = cross(ab, ac), nn = dot(n, n);
  if (!(nn > 1e-24)) return null;
  // a + ((|ac|^2 (n x ab) + |ab|^2 (ac x n)) / (2 |n|^2))
  return add(a, scale(add(scale(cross(n, ab), dot(ac, ac)), scale(cross(ac, n), dot(ab, ab))), 1 / (2 * nn)));
}

export function distanceToSegment(p, a, b) {
  const ab = sub(b, a), l2 = dot(ab, ab);
  if (!(l2 > 0)) return norm(sub(p, a));
  const t = Math.max(0, Math.min(1, dot(sub(p, a), ab) / l2));
  return norm(sub(p, add(a, scale(ab, t))));
}

// The shortest distance between two segments (a1-a2 and b1-b2), by checking each end against the other segment and the crossing of the two lines when it lies inside both.
export function segmentDistance(a1, a2, b1, b2) {
  const d1 = sub(a2, a1), d2 = sub(b2, b1), r = sub(a1, b1), a = dot(d1, d1), e = dot(d2, d2), f = dot(d2, r);
  let s, t;
  if (a <= 1e-24 && e <= 1e-24) return norm(r);
  if (a <= 1e-24) { s = 0; t = Math.max(0, Math.min(1, f / e)); }
  else {
    const c = dot(d1, r);
    if (e <= 1e-24) { t = 0; s = Math.max(0, Math.min(1, -c / a)); }
    else {
      const b = dot(d1, d2), denom = a * e - b * b;
      s = denom > 1e-18 ? Math.max(0, Math.min(1, (b * f - c * e) / denom)) : 0;
      t = (b * s + f) / e;
      if (t < 0) { t = 0; s = Math.max(0, Math.min(1, -c / a)); } else if (t > 1) { t = 1; s = Math.max(0, Math.min(1, (b - c) / a)); }
    }
  }
  return norm(sub(add(a1, scale(d1, s)), add(b1, scale(d2, t))));
}

// ---- how entities relate ----------------------------------------------------------------------------------------------------------------------------------------------------

// A length in millimetres, as short as it can be ("12 mm", "0.4 mm").
export const mm = metres => `${Number((metres * 1000).toFixed(Math.abs(metres) < 0.01 ? 2 : 1))} mm`;
const area = squareMetres => { const sq = squareMetres * 1e6; return `${Number(sq.toFixed(sq < 100 ? 2 : sq < 10000 ? 1 : 0))} mm²`; };
const degrees = d => `${Number(d.toFixed(1))}°`;
const vec = v => `(${v.map(c => Number(c.toFixed(3))).join(', ')})`;
const PARALLEL = Math.cos(0.5 * Math.PI / 180);

// The angle between two directions that have no sense (a line, a plane's normal), 0 to 90 degrees.
export const acuteAngle = (a, b) => deg(Math.acos(Math.min(1, Math.abs(dot(unit(a), unit(b))))));

// The point an entity stands for in a distance: a corner, the middle of an edge, the middle of a face.
const pointOf = entity => entity.kind === 'vertex' ? entity.facts.point : entity.kind === 'edge' ? entity.facts.centre || entity.facts.middle : entity.facts.centroid;

// How two picked entities relate: { title, text } for the bar. Each entity is { kind: 'face' | 'edge' | 'vertex', label?, facts }.
export function pairMeasure(a, b) {
  const [x, y] = ORDER[a.kind] <= ORDER[b.kind] ? [a, b] : [b, a];   // vertex, then edge, then face
  const pair = `${x.kind}-${y.kind}`, fx = x.facts, fy = y.facts;
  const planeGap = (p, face) => Math.abs(dot(sub(p, face.centroid), face.normal));
  switch (pair) {
    case 'vertex-vertex': { const d = sub(fy.point, fx.point); return { text: `${mm(norm(d))} apart (Δx ${mm(d[0])}, Δy ${mm(d[1])}, Δz ${mm(d[2])})` }; }
    case 'vertex-edge': return fy.shape === 'line' ? { text: `${mm(distanceToSegment(fx.point, fy.start, fy.end))} from the edge` } : { text: `${mm(norm(sub(fx.point, pointOf(y))))} from the middle of the edge` };
    case 'vertex-face': return fy.normal ? { text: `${mm(planeGap(fx.point, fy))} from the plane of the face` } : { text: `${mm(norm(sub(fx.point, fy.centroid)))} from the middle of the face` };
    case 'edge-edge': {
      if (fx.shape === 'line' && fy.shape === 'line') {
        const angle = acuteAngle(fx.direction, fy.direction), gap = segmentDistance(fx.start, fx.end, fy.start, fy.end);
        return { text: angle < 0.5 ? `parallel, ${mm(gap)} apart` : `${degrees(angle)} between them, ${mm(gap)} apart at the nearest` };
      }
      if (fx.centre && fy.centre && fx.shape === 'circle' && fy.shape === 'circle') {
        const axial = acuteAngle(fx.normal, fy.normal) < 0.5 ? ` (${mm(Math.abs(dot(sub(fy.centre, fx.centre), unit(fx.normal))))} along the axis)` : '';
        return { text: `centres ${mm(norm(sub(fy.centre, fx.centre)))} apart${axial}, radii ${mm(fx.radius)} and ${mm(fy.radius)}` };
      }
      return { text: `${mm(norm(sub(pointOf(y), pointOf(x))))} between the middles of the edges` };
    }
    case 'edge-face': {
      if (fx.shape === 'line' && fy.normal) {
        const sine = Math.abs(dot(fx.direction, fy.normal));
        return sine < Math.sin(0.5 * Math.PI / 180) ? { text: `parallel to the face, ${mm(planeGap(fx.middle, fy))} from its plane` } : { text: `${degrees(deg(Math.asin(Math.min(1, sine))))} to the face` };
      }
      if (fx.shape === 'circle' && fy.normal) {
        const along = acuteAngle(fx.normal, fy.normal) < 0.5;
        return { text: along ? `circle parallel to the face, centre ${mm(planeGap(fx.centre, fy))} from its plane` : `circle centre ${mm(planeGap(fx.centre, fy))} from the plane of the face` };
      }
      return { text: `${mm(norm(sub(pointOf(y), pointOf(x))))} between the middles` };
    }
    case 'face-face': {
      if (fx.normal && fy.normal) {
        const angle = acuteAngle(fx.normal, fy.normal);
        if (angle < 0.5) return { text: `parallel, ${mm(planeGap(fy.centroid, fx))} apart` };
        return { text: `${degrees(angle)} between the planes (${degrees(180 - angle)} the other way)` };
      }
      return { text: `${mm(norm(sub(fy.centroid, fx.centroid)))} between the middles of the faces` };
    }
    default: return null;
  }
}
const ORDER = { vertex: 0, edge: 1, face: 2 };

// One entity in words.
export function describeEntity(entity) {
  const f = entity.facts;
  if (entity.kind === 'vertex') return { title: 'Corner', text: `at ${vec(f.point.map(c => c * 1000))} mm` };
  if (entity.kind === 'face') {
    const extent = f.bounds ? [0, 1, 2].map(i => f.bounds.max[i] - f.bounds.min[i]) : null;
    return { title: f.planar ? 'Flat face' : 'Curved face', text: `${area(f.area)}${f.normal ? `, normal ${vec(f.normal.map(c => Number(c.toFixed(3))))}` : extent ? `, ${extent.map(mm).join(' × ')} box` : ''}` };
  }
  if (f.shape === 'line') return { title: 'Edge', text: `straight, ${mm(f.length)} long` };
  if (f.shape === 'circle') {
    const whole = f.closed ? 'circle' : 'arc';
    return { title: 'Edge', text: `${whole} radius ${mm(f.radius)} (⌀ ${mm(f.radius * 2)}), ${mm(f.length)} long` };
  }
  return { title: 'Edge', text: `curve, ${mm(f.length)} long` };
}

// The bar for a set of picked entities: one in words; two the way they relate; more a count by kind.
export function describeEntities(entities = []) {
  const list = entities.filter(e => e?.facts);
  if (!list.length) return null;
  if (list.length === 1) return describeEntity(list[0]);
  if (list.length === 2) {
    const relation = pairMeasure(list[0], list[1]);
    const names = list.map(e => describeEntity(e).title);
    return { title: names.join(' ↔ '), text: relation ? relation.text : 'no measure for these two' };
  }
  const kinds = { face: 0, edge: 0, vertex: 0 };
  list.forEach(e => kinds[e.kind]++);
  const parts = [['face', 'faces'], ['edge', 'edges'], ['vertex', 'corners']].filter(([k]) => kinds[k]).map(([k, name]) => `${kinds[k]} ${name}`);
  const faces = list.filter(e => e.kind === 'face'), total = faces.reduce((s, e) => s + e.facts.area, 0), length = list.filter(e => e.kind === 'edge').reduce((s, e) => s + e.facts.length, 0);
  const extra = [faces.length ? `faces ${area(total)}` : '', length ? `edges ${mm(length)}` : ''].filter(Boolean).join(', ');
  return { title: parts.join(', '), text: extra || 'selected' };
}

// ---- the pointer -----------------------------------------------------------------------------------------------------------------------------------------------------------

// The pointer for the thing under the cursor: a face (a small square), an edge (a slanted line), a corner (a dot), each with a small arrow so it still reads as a pointer.
// A data-URL cursor with a plain fallback, as a CSS value.
const ICONS = {
  face: '<rect x="12" y="12" width="9" height="9" fill="#ffb020" stroke="#222" stroke-width="1"/>',
  edge: '<line x1="12" y1="21" x2="22" y2="11" stroke="#222" stroke-width="4" stroke-linecap="round"/><line x1="12" y1="21" x2="22" y2="11" stroke="#ffb020" stroke-width="2" stroke-linecap="round"/>',
  vertex: '<circle cx="17" cy="17" r="4.5" fill="#ffb020" stroke="#222" stroke-width="1"/>'
};
export function entityCursor(kind, adding = false) {
  const icon = ICONS[kind];
  if (!icon) return adding ? 'copy' : 'pointer';
  const plus = adding ? '<path d="M24 4v8M20 8h8" stroke="#222" stroke-width="2"/>' : '';
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><path d="M2 2 L2 17 L6 13 L9 20 L12 19 L9 12 L15 12 Z" fill="#fff" stroke="#222" stroke-width="1"/>${icon}${plus}</svg>`;
  return `url("data:image/svg+xml;utf8,${encodeURIComponent(svg)}") 2 2, ${adding ? 'copy' : 'pointer'}`;
}

// What Select filter + the entity mode allow: mode 'body' picks bodies only (today's click), 'face', 'edge', or 'all' (a corner or edge near the cursor, else the face).
export const ENTITY_MODES = [['body', 'Bodies'], ['face', 'Faces'], ['edge', 'Edges'], ['vertex', 'Corners'], ['all', 'All']];
// 'vertex' takes a corner only (the pick returns nothing when no corner is near the pointer); 'all' takes a corner, an edge or a face.
export const pickOptions = mode => ({ only: mode === 'face' ? 'face' : mode === 'edge' ? 'edge' : mode === 'vertex' ? 'vertex' : null, snap: mode === 'all' || mode === 'vertex' ? 'vertex' : null });

// Keys for the pick mode. SolidWorks uses E, X and V, but here E, X and V already run Extrude, Mirror and Show or hide body, and F6 is Fit,
// so the pick mode takes Shift + letter, F5 to step through the modes and F7 to switch the filters off (Bodies) and back.
export const MODE_KEYS = { body: 'Shift+B', face: 'Shift+F', edge: 'Shift+E', vertex: 'Shift+V', all: 'Shift+A' };
export const MODE_STEP_KEY = 'F5', MODE_TOGGLE_KEY = 'F7';
export const nextMode = mode => { const ids = ENTITY_MODES.map(([id]) => id), at = ids.indexOf(mode); return ids[(at + 1) % ids.length]; };
// F7: from a filter mode to Bodies, remembering the mode; from Bodies back to the remembered one (Faces the first time). Returns { mode, last }.
export const toggleFilters = (mode, last) => mode === 'body' ? { mode: last && last !== 'body' ? last : 'face', last } : { mode: 'body', last: mode };
export const modeTitle = (id, text) => `${text} (${MODE_KEYS[id]})`;
