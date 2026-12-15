// The edge lines drawn over a solid: the borders between its faces, where they meet at an angle.
//
// They were worked out from the triangles alone (every crease over 28 degrees, THREE.EdgesGeometry). On a rounded shape the mesher leaves thin triangles whose
// own normals point anywhere, so lines appeared in the middle of a smooth face (a saddle's fillets, 2026-12-13). The kernel says which triangles belong
// to which face (`face_ends`), so: a line is never drawn inside a face; and whether two faces meet smoothly is asked of the face normals on both sides, weighted
// by area (a sliver counts for nothing) and judged over the whole shared edge, not one triangle pair at a time.
// shapeEdgeSegments is pure: flat position and index lists in, a flat list of segments (two points each) out. Tested in ui/test-shape-edges.mjs.

import * as THREE from 'three';

export const SHARP_DEGREES = 20;   // two faces that meet at less are smooth: a fillet's first strip leans up to half a mesh step (7 degrees at normal quality)
const GRID = 1e-6;                 // points of two faces nearer than this are one point (the kernel writes a shared edge's points once for each face)

// One number per distinct point among the vertices `wanted`: the same for two vertices that lie within GRID of each other.
function welded(positions, wanted) {
  const cells = new Map(), ids = new Map();
  let next = 0;
  const near = value => { const cell = value / GRID, low = Math.floor(cell), rest = cell - low; return rest < 0.25 ? [low, low - 1] : rest > 0.75 ? [low, low + 1] : [low]; };
  for (const vertex of wanted) {
    const xs = near(positions[vertex * 3]), ys = near(positions[vertex * 3 + 1]), zs = near(positions[vertex * 3 + 2]);
    let id;
    for (const x of xs) for (const y of ys) for (const z of zs) if (id === undefined) id = cells.get(`${x},${y},${z}`);
    if (id === undefined) id = next++;
    const own = `${xs[0]},${ys[0]},${zs[0]}`;
    if (!cells.has(own)) cells.set(own, id);
    ids.set(vertex, id);
  }
  return { ids, count: next };
}

// The flat segment list (x, y, z, x, y, z ...) of a mesh cut into faces by `faceEnds`; null when the mesh does not say its faces.
export function shapeEdgeSegments(positions, index, faceEnds, sharpDegrees = SHARP_DEGREES) {
  if (!Array.isArray(faceEnds) || !faceEnds.length || !index?.length || faceEnds[faceEnds.length - 1] * 3 !== index.length) return null;
  const borders = [], wanted = new Set(), vertexCount = positions.length / 3;
  let start = 0;
  for (let face = 0; face < faceEnds.length; face++) {
    const end = faceEnds[face], sides = new Map(), normals = new Map();
    for (let t = start; t < end; t++) {
      const a = index[t * 3], b = index[t * 3 + 1], c = index[t * 3 + 2];
      const ax = positions[a * 3], ay = positions[a * 3 + 1], az = positions[a * 3 + 2];
      const ux = positions[b * 3] - ax, uy = positions[b * 3 + 1] - ay, uz = positions[b * 3 + 2] - az;
      const vx = positions[c * 3] - ax, vy = positions[c * 3 + 1] - ay, vz = positions[c * 3 + 2] - az;
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;   // twice the area long: the weighting
      for (const v of [a, b, c]) { const sum = normals.get(v); if (sum) { sum[0] += nx; sum[1] += ny; sum[2] += nz; } else normals.set(v, [nx, ny, nz]); }
      for (const [p, q] of [[a, b], [b, c], [c, a]]) {
        const key = p < q ? p * vertexCount + q : q * vertexCount + p;
        if (sides.has(key)) sides.set(key, null); else sides.set(key, [p, q]);   // used twice: inside the face
      }
    }
    for (const side of sides.values()) {
      if (!side) continue;
      const [p, q] = side, n = normals.get(p), m = normals.get(q);
      wanted.add(p); wanted.add(q);
      borders.push({ face, p, q, normal: [n[0] + m[0], n[1] + m[1], n[2] + m[2]] });
    }
    start = end;
  }
  const { ids, count } = welded(positions, wanted), joins = new Map();
  for (const border of borders) {
    const a = ids.get(border.p), b = ids.get(border.q);
    if (a === b) continue;   // a side with no length (the pole of a sphere)
    const key = a < b ? a * count + b : b * count + a;
    if (joins.has(key)) joins.get(key).push(border); else joins.set(key, [border]);
  }
  const limit = Math.cos(sharpDegrees * Math.PI / 180), out = [], pairs = new Map();
  const draw = ({ p, q }) => { for (const v of [p, q]) out.push(positions[v * 3], positions[v * 3 + 1], positions[v * 3 + 2]); };
  for (const sides of joins.values()) {
    if (sides.length !== 2) { draw(sides[0]); continue; }   // the open border of a surface, or more than two faces on one edge
    const [one, two] = sides, n = one.normal, m = two.normal;
    const size = Math.hypot(...n) * Math.hypot(...m), cosine = size > 0 ? (n[0] * m[0] + n[1] * m[1] + n[2] * m[2]) / size : 1;
    const a = one.p * 3, b = one.q * 3, key = Math.min(one.face, two.face) * faceEnds.length + Math.max(one.face, two.face);
    const row = { side: one, ends: [ids.get(one.p), ids.get(one.q)], sharp: cosine < limit, length: Math.hypot(positions[a] - positions[b], positions[a + 1] - positions[b + 1], positions[a + 2] - positions[b + 2]) };
    if (pairs.has(key)) pairs.get(key).push(row); else pairs.set(key, [row]);
  }
  for (const rows of pairs.values()) for (const edge of connected(rows)) {
    let sharp = 0, whole = 0;
    for (const row of edge) { whole += row.length; if (row.sharp) sharp += row.length; }
    if (sharp < whole * 0.25) continue;                       // a smooth edge with a bad spot
    for (const row of edge) if (row.sharp || sharp > whole * 0.75) draw(row.side);   // a sharp edge with one is drawn whole; an edge that fades out, where it is sharp
  }
  return new Float32Array(out);
}

// The pieces two faces share, grouped into the edges they make up (joined end to end).
function connected(rows) {
  if (rows.length === 1) return [rows];
  const parent = rows.map((_, i) => i), top = i => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; }, at = new Map();
  rows.forEach((row, i) => row.ends.forEach(end => { if (at.has(end)) parent[top(i)] = top(at.get(end)); else at.set(end, i); }));
  const groups = new Map();
  rows.forEach((row, i) => { const key = top(i); if (groups.has(key)) groups.get(key).push(row); else groups.set(key, [row]); });
  return [...groups.values()];
}

/** The edge lines of a solid's geometry. A mesh that does not say its faces (an imported one) falls back on its creases over 28 degrees. */
export function shapeEdgesGeometry(geometry, faceEnds) {
  const segments = shapeEdgeSegments(geometry.attributes.position.array, geometry.index?.array, faceEnds);
  if (!segments) return new THREE.EdgesGeometry(geometry, 28);
  const lines = new THREE.BufferGeometry();
  lines.setAttribute('position', new THREE.BufferAttribute(segments, 3));
  return lines;
}
