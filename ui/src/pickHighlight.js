// What a point-pick hover lights up: the whole B-rep face under the cursor, or the whole edge.
// The kernel sends `face_ends` with each solid mesh: the triangles of face k end at face_ends[k], so a hit triangle maps to its exact face
// (no guessing from normals). Edges are the drawn segments (pairs of points, EdgesGeometry); an edge is the chain of segments that
// join end to end without a sharp turn.

// The [start, end) triangle range of the face that holds triangle `triangle`, or null when the mesh carries no face ranges.
export function faceTriangleRange(faceEnds, triangle) {
  if (!Array.isArray(faceEnds) || !faceEnds.length || !(triangle >= 0)) return null;
  let low = 0, high = faceEnds.length - 1;
  while (low < high) {   // the first face whose end is past the triangle
    const middle = (low + high) >> 1;
    if (faceEnds[middle] > triangle) high = middle; else low = middle + 1;
  }
  return faceEnds[low] > triangle ? [low === 0 ? 0 : faceEnds[low - 1], faceEnds[low]] : null;
}

const key = (positions, vertex) => `${positions[vertex * 3].toFixed(6)},${positions[vertex * 3 + 1].toFixed(6)},${positions[vertex * 3 + 2].toFixed(6)}`;

// The segments of the edge that holds `seed` (a segment number): neighbours that share an end point and turn less than `maxTurnDegrees`.
// `positions` is the flat x, y, z list of a segment geometry (two points per segment). Returns segment numbers, the seed first.
export function edgeChain(positions, seed, maxTurnDegrees = 35) {
  const count = Math.floor(positions.length / 6);
  if (!(seed >= 0 && seed < count)) return [];
  const ends = new Map();   // point -> segments that touch it
  for (let segment = 0; segment < count; segment++) for (const vertex of [segment * 2, segment * 2 + 1]) {
    const name = key(positions, vertex);
    if (!ends.has(name)) ends.set(name, []);
    ends.get(name).push(segment);
  }
  const direction = segment => {
    const a = segment * 6, d = [positions[a + 3] - positions[a], positions[a + 4] - positions[a + 1], positions[a + 5] - positions[a + 2]];
    const length = Math.hypot(...d) || 1;
    return d.map(c => c / length);
  };
  const limit = Math.cos(maxTurnDegrees * Math.PI / 180), chain = [seed], seen = new Set([seed]), queue = [seed];
  while (queue.length) {
    const segment = queue.pop(), here = direction(segment);
    for (const vertex of [segment * 2, segment * 2 + 1]) {
      const touching = (ends.get(key(positions, vertex)) || []).filter(other => !seen.has(other));
      if (touching.length !== 1) continue;   // a corner where three edges meet ends the edge
      const other = touching[0], there = direction(other);
      if (Math.abs(here[0] * there[0] + here[1] * there[1] + here[2] * there[2]) < limit) continue;   // a sharp turn is a different edge
      seen.add(other); chain.push(other); queue.push(other);
    }
  }
  return chain;
}

// Which way an edge flange bends at a sheet edge a→b (two [x, y, z] points): the outward unit normal of the broad face beside the edge, as the
// kernel takes it. A sheet's edge lies between a broad face and the thin end face, so among the triangles that have a side along a→b the broad
// face is the wide one and the end face the narrow one. Returns null when the edge is not such an edge (a corner edge of the sheet, an edge in
// the middle of a flat face), so the viewer shows no arrow where a flange would be refused. `index` is the flat triangle index list (or null for
// a mesh without one); `centre` is the middle of the solid, to point the normal outward whichever way the triangles wind.
export function broadFaceNormal(positions, index, a, b, centre, span = 0) {   // span: the whole edge's length when [a, b] is one piece of a curved edge
  const sub = (p, q) => [p[0] - q[0], p[1] - q[1], p[2] - q[2]], dot = (p, q) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
  const cross = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]], norm = p => Math.hypot(p[0], p[1], p[2]);
  const ab = sub(b, a), length = norm(ab);
  if (!(length > 0)) return null;
  const direction = ab.map(c => c / length), tolerance = length * 1e-4 + 1e-9;
  const onSegment = p => {
    const rel = sub(p, a), along = dot(rel, direction);
    return along >= -tolerance && along <= length + tolerance && norm(sub(rel, direction.map(c => c * along))) <= tolerance;
  };
  const vertex = i => [positions[i * 3], positions[i * 3 + 1], positions[i * 3 + 2]];
  const count = index ? Math.floor(index.length / 3) : Math.floor(positions.length / 9), beside = [];
  for (let triangle = 0; triangle < count; triangle++) {
    const corners = [0, 1, 2].map(k => vertex(index ? index[triangle * 3 + k] : triangle * 3 + k));
    for (let side = 0; side < 3; side++) {
      const p = corners[side], q = corners[(side + 1) % 3], r = corners[(side + 2) % 3];
      if (!onSegment(p) || !onSegment(q) || norm(sub(q, p)) <= tolerance) continue;
      const normal = cross(sub(q, p), sub(r, p)), area = norm(normal);
      if (!(area > 1e-12)) continue;
      beside.push({ normal: normal.map(c => c / area), extent: area / norm(sub(q, p)), at: [(p[0] + q[0] + r[0]) / 3, (p[1] + q[1] + r[1]) / 3, (p[2] + q[2] + r[2]) / 3] });
    }
  }
  if (beside.length < 2) return null;
  const broad = beside.reduce((best, item) => (item.extent > best.extent ? item : best));
  const thin = beside.filter(item => Math.abs(dot(item.normal, broad.normal)) < 0.99).reduce((best, item) => (!best || item.extent > best.extent ? item : best), null);
  if (!thin || thin.extent > Math.max(length, span) * 0.5 || broad.extent < thin.extent * 1.5) return null;   // the end face is narrow beside the edge (a curved edge: beside the whole edge), the broad face wide
  const outward = dot(broad.normal, sub(broad.at, centre)) >= 0 ? broad.normal : broad.normal.map(c => -c);
  return outward;
}
