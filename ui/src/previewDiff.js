// What a feature panel's preview changed, for the red and tinted drawing (F-c): the material taken away, and the surfaces that are new. There is no Boolean in the browser, so the
// difference is an approximation, said as such in the view:
//  - removed material: rays are cast along one axis through a grid of columns across the model; in each column the stretches inside the solids before the change and not inside after
//    it are the removed pieces (even-odd counting of the crossings, so closed meshes are assumed). The result is columns, not a surface: sides are stepped by one grid cell.
//  - new surfaces: a face of the new mesh counts as new when no face of the old meshes has the same area, middle and size (faces a cut only trims count as new: they did change).
// Rows are the server's mesh rows: { vertices: [[x, y, z]] metres, triangles: [[a, b, c]], face_ends }. Pure; tested in ui/test-preview-diff.mjs.

const AXES = [[1, 2], [0, 2], [0, 1]];   // for a ray along axis k, the two axes the columns are laid out on

// The bounding box of rows: { min, max } or null.
export function boxOfRows(rows = []) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (const row of rows) for (const v of row.vertices || []) for (let i = 0; i < 3; i++) { if (v[i] < min[i]) min[i] = v[i]; if (v[i] > max[i]) max[i] = v[i]; }
  return min[0] <= max[0] ? { min, max } : null;
}

// The column grid over a box: rays along the shortest axis (the most columns across the broad faces), `count` columns along the longer of the other two.
export function columnGrid(box, count = 80) {
  if (!box) return null;
  const size = box.max.map((value, i) => value - box.min[i]);
  const axis = size.indexOf(Math.min(...size)), [u, v] = AXES[axis], cell = Math.max(size[u], size[v]) / count;
  if (!(cell > 0)) return null;
  return { axis, u, v, cell, origin: [box.min[u], box.min[v]], nu: Math.max(1, Math.ceil(size[u] / cell)), nv: Math.max(1, Math.ceil(size[v] / cell)), start: box.min[axis], end: box.max[axis] };
}

// Where the rays along `grid.axis` are inside the solids of `rows` (their union): Map(column number -> [[t0, t1], ...]) with t along the axis, pieces sorted and merged.
export function insideIntervals(rows, grid) {
  const { u, v, axis, cell, origin, nu, nv } = grid, pieces = new Map();   // pieces: column -> the stretches inside any body (each body counted on its own, then united)
  const jitter = cell * 0.0137, jitterV = cell * 0.0059;   // keep the rays off the shared edges of triangles, where one ray would count two crossings
  for (const row of rows) {
    const vertices = row.vertices || [], hits = new Map();
    for (const [a, b, c] of row.triangles || []) {
      const p = vertices[a], q = vertices[b], r = vertices[c];
      if (!p || !q || !r) continue;
      const area = (q[u] - p[u]) * (r[v] - p[v]) - (q[v] - p[v]) * (r[u] - p[u]);
      if (Math.abs(area) < 1e-18) continue;   // seen edge-on from the ray: no crossing
      const i0 = Math.max(0, Math.floor((Math.min(p[u], q[u], r[u]) - origin[0] - jitter) / cell)), i1 = Math.min(nu - 1, Math.floor((Math.max(p[u], q[u], r[u]) - origin[0] - jitter) / cell));
      const j0 = Math.max(0, Math.floor((Math.min(p[v], q[v], r[v]) - origin[1] - jitterV) / cell)), j1 = Math.min(nv - 1, Math.floor((Math.max(p[v], q[v], r[v]) - origin[1] - jitterV) / cell));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const x = origin[0] + (i + 0.5) * cell + jitter, y = origin[1] + (j + 0.5) * cell + jitterV;
        const w0 = ((q[u] - x) * (r[v] - y) - (q[v] - y) * (r[u] - x)) / area, w1 = ((r[u] - x) * (p[v] - y) - (r[v] - y) * (p[u] - x)) / area, w2 = 1 - w0 - w1;
        if (w0 < 0 || w1 < 0 || w2 < 0) continue;
        const t = w0 * p[axis] + w1 * q[axis] + w2 * r[axis], key = j * nu + i;
        if (!hits.has(key)) hits.set(key, []);
        hits.get(key).push(t);
      }
    }
    for (const [key, list] of hits) {   // even-odd inside this one body
      list.sort((x, y) => x - y);
      if (!pieces.has(key)) pieces.set(key, []);
      for (let k = 0; k + 1 < list.length; k += 2) pieces.get(key).push([list[k], list[k + 1]]);
    }
  }
  const out = new Map();
  for (const [key, list] of pieces) {
    list.sort((x, y) => x[0] - y[0]);
    const merged = [];
    for (const piece of list) { const last = merged[merged.length - 1]; if (last && piece[0] <= last[1] + 1e-12) last[1] = Math.max(last[1], piece[1]); else merged.push([...piece]); }
    if (merged.length) out.set(key, merged);
  }
  return out;
}

// The pieces of `a` that are not in `b` (both interval lists, sorted and merged).
export function subtractIntervals(a, b = []) {
  const out = [];
  for (const [s, e] of a) {
    let from = s;
    for (const [bs, be] of b) {
      if (be <= from || bs >= e) continue;
      if (bs > from) out.push([from, bs]);
      from = Math.max(from, be);
      if (from >= e) break;
    }
    if (from < e) out.push([from, e]);
  }
  return out.filter(([s, e]) => e - s > 1e-9);
}

// A short signature of a row: its counts and the sums of its vertex coordinates. The same body built twice gives the same signature.
function rowSignature(row) {
  const v = row.vertices || [];
  let x = 0, y = 0, z = 0, squares = 0, weighted = 0;   // plain sums alone do not see a symmetric change (a bigger fillet on a symmetric body): squares and index-weighted sums do
  v.forEach((p, i) => { x += p[0]; y += p[1]; z += p[2]; squares += 1.3 * p[0] * p[0] + 1.7 * p[1] * p[1] + 2.1 * p[2] * p[2]; weighted += (i + 1) * (p[0] + 2 * p[1] + 3 * p[2]); });
  return `${v.length}|${row.triangles?.length || 0}|${x.toFixed(8)}|${y.toFixed(8)}|${z.toFixed(8)}|${squares.toFixed(9)}|${weighted.toFixed(6)}`;
}

// The rows of each list that have no identical row (same shape, same place) in the other: [before, after] with the unchanged bodies taken out of both.
export function withoutSame(before, after) {
  const was = new Map();
  for (const row of before) { const key = rowSignature(row); was.set(key, [...(was.get(key) || []), row]); }
  const keptAfter = [];
  for (const row of after) {
    const key = rowSignature(row), list = was.get(key);
    if (list?.length) list.pop(); else keptAfter.push(row);
  }
  return [[...was.values()].flat(), keptAfter];
}

// The material that the change took away: { grid, columns: [{ i, j, t0, t1 }], volume } where volume (cubic metres) is the sum of the columns, or null when there is nothing to compare.
export function removedMaterial(before, after, { count = 80, minGap = 0 } = {}) {
  const changed = withoutSame(before, after);   // the grid covers only the bodies that changed, so a small cut in a big model still gets fine columns (the others still count inside it)
  if (!changed[0].length) return null;
  const grid = columnGrid(boxOfRows([...changed[0], ...changed[1]]), count);
  if (!grid) return null;
  const was = insideIntervals(before, grid), now = insideIntervals(after, grid), columns = [];
  let volume = 0;
  for (const [key, pieces] of was) {
    for (const [t0, t1] of subtractIntervals(pieces, now.get(key))) {
      if (t1 - t0 <= minGap) continue;
      columns.push({ i: key % grid.nu, j: Math.floor(key / grid.nu), t0, t1 });
      volume += grid.cell * grid.cell * (t1 - t0);
    }
  }
  return { grid, columns, volume };
}

// A name for a face that is the same for the same face in two builds: its area (3 significant digits), its middle (to 0.01 mm) and its box size (to 0.01 mm).
function faceKey(area, centre, size) {
  const digits = area > 0 ? Math.pow(10, Math.floor(Math.log10(area)) - 2) : 1;
  const r = x => Math.round(x * 1e5);
  return `${Math.round(area / digits)}@${digits.toExponential(0)}|${centre.map(r).join(',')}|${size.map(r).join(',')}`;
}

// The faces of a row, each as { key, start, end } (triangle range).
export function rowFaces(row) {
  const ends = row.face_ends, vertices = row.vertices || [], triangles = row.triangles || [];
  if (!Array.isArray(ends) || !ends.length) return [];
  const faces = [];
  let start = 0;
  for (const end of ends) {
    let area = 0;
    const centre = [0, 0, 0], min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let t = start; t < end; t++) {
      const [a, b, c] = triangles[t], p = vertices[a], q = vertices[b], r = vertices[c];
      const n = [(q[1] - p[1]) * (r[2] - p[2]) - (q[2] - p[2]) * (r[1] - p[1]), (q[2] - p[2]) * (r[0] - p[0]) - (q[0] - p[0]) * (r[2] - p[2]), (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])];
      const s = Math.hypot(...n) / 2;
      area += s;
      for (let i = 0; i < 3; i++) { centre[i] += s * (p[i] + q[i] + r[i]) / 3; for (const w of [p, q, r]) { if (w[i] < min[i]) min[i] = w[i]; if (w[i] > max[i]) max[i] = w[i]; } }
    }
    if (area > 0 && end > start) faces.push({ key: faceKey(area, centre.map(x => x / area), max.map((x, i) => x - min[i])), start, end });
    start = end;
  }
  return faces;
}

// The faces of `after` rows that no face of `before` rows matches: Map(row id -> [{ start, end }]) (triangle ranges).
export function newFaces(before, after) {
  const known = new Set();
  for (const row of before) for (const face of rowFaces(row)) known.add(face.key);
  const out = new Map();
  for (const row of after) {
    const fresh = rowFaces(row).filter(face => !known.has(face.key)).map(({ start, end }) => ({ start, end }));
    if (fresh.length) out.set(row.id, fresh);
  }
  return out;
}
