// Tangent chains and loops of edges (V3). Edges are drawn segments (flat x, y, z lists, two points a segment). Pure; tested in ui/test-entity-pick.mjs.

const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => { const n = Math.hypot(a[0], a[1], a[2]); return n > 0 ? [a[0] / n, a[1] / n, a[2] / n] : [0, 0, 0]; };
const at = (p, i) => [p[i * 3], p[i * 3 + 1], p[i * 3 + 2]];
const vkey = (p, i) => `${Math.round(p[i * 3] * 1e6)},${Math.round(p[i * 3 + 1] * 1e6)},${Math.round(p[i * 3 + 2] * 1e6)}`;

// The segments of the tangent chain that holds `seed`: from each end, the neighbour that carries on within `tolerance` degrees of straight on, even where other edges meet there
// (a slot outline where a hole's edge also touches). Several smooth continuations: the straightest. Returns segment numbers, the seed first. (pickHighlight.edgeChain, by
// contrast, stops at every junction of three or more.)
export function tangentEdgeChain(edgePositions, seed, tolerance = 15) {
  const count = Math.floor(edgePositions.length / 6);
  if (!(seed >= 0 && seed < count)) return [];
  const touch = new Map();
  for (let s = 0; s < count; s++) for (const v of [s * 2, s * 2 + 1]) { const k = vkey(edgePositions, v); if (!touch.has(k)) touch.set(k, []); touch.get(k).push(v); }
  const away = v => unit(sub(at(edgePositions, v % 2 === 0 ? v + 1 : v - 1), at(edgePositions, v)));   // from the end `v` along its own segment
  const limit = Math.cos(tolerance * Math.PI / 180), chain = [seed], seen = new Set(chain);
  for (const first of [seed * 2, seed * 2 + 1]) {
    let here = first;
    for (;;) {
      const direction = away(here), candidates = (touch.get(vkey(edgePositions, here)) || []).filter(v => !seen.has(Math.floor(v / 2)));
      let best = null, bestDot = -limit;   // the next one leaves the point the opposite way round
      for (const v of candidates) { const d = dot(direction, away(v)); if (d < bestDot) { bestDot = d; best = v; } }
      if (best === null) break;
      seen.add(Math.floor(best / 2)); chain.push(Math.floor(best / 2));
      here = best % 2 === 0 ? best + 1 : best - 1;   // go on from the far end of that segment
    }
  }
  return chain;
}

// Splits segment numbers into edges: groups that join end to end where exactly two of them meet at a smooth turn (the rule pickHighlight.edgeChain uses). Returns lists of segment numbers.
export function groupEdges(edgePositions, segments, tolerance = 35) {
  const limit = Math.cos(tolerance * Math.PI / 180), touch = new Map(), done = new Set(), groups = [];
  for (const s of segments) for (const v of [s * 2, s * 2 + 1]) { const k = vkey(edgePositions, v); if (!touch.has(k)) touch.set(k, []); touch.get(k).push(s); }
  const dir = s => unit(sub(at(edgePositions, s * 2 + 1), at(edgePositions, s * 2)));
  for (const seed of segments) {
    if (done.has(seed)) continue;
    const group = [seed], queue = [seed];
    done.add(seed);
    while (queue.length) {
      const s = queue.pop();
      for (const v of [s * 2, s * 2 + 1]) {
        const others = (touch.get(vkey(edgePositions, v)) || []).filter(o => !done.has(o));
        if (others.length !== 1 || Math.abs(dot(dir(s), dir(others[0]))) < limit) continue;
        done.add(others[0]); group.push(others[0]); queue.push(others[0]);
      }
    }
    groups.push(group);
  }
  return groups;
}

// ---- the kernel's own edges -------------------------------------------------------------------------------------------------------------------------------------------
// The kernel sends no edge ids, but it sends each face's triangles (face_ends), and entityPick.faceTopology turns them into `byEdge`: for every triangle side on a face's
// boundary, the faces it borders. A drawn segment lies between two faces, and one edge of the solid is the run of segments between the same two faces: a straight edge
// that runs on into a tangent arc (a rounded corner) changes the face on one side where the arc starts, so the two are told apart. (pickHighlight.edgeChain, which joins
// any smooth turn under 35 degrees, took them for one edge, and a click lit a whole outline.)

// The two faces either side of a segment, as "a,b" (sorted face numbers), or null when the segment is not on a face boundary (the topology does not know it).
export function segmentFaces(edgePositions, segment, byEdge) {
  const a = vkey(edgePositions, segment * 2), b = vkey(edgePositions, segment * 2 + 1);
  const faces = byEdge?.get(a < b ? `${a}|${b}` : `${b}|${a}`);
  return faces && faces.length >= 2 ? [...new Set(faces)].sort((x, y) => x - y).join(',') : null;
}

// The segments of the solid's edge that holds `seed`: the run joined end to end between the same two faces. [] when the seed's faces are not known (the caller falls back).
export function kernelEdgeChain(edgePositions, seed, byEdge) {
  const count = Math.floor(edgePositions.length / 6), pair = seed >= 0 && seed < count ? segmentFaces(edgePositions, seed, byEdge) : null;
  if (!pair) return [];
  const ends = new Map();
  for (let segment = 0; segment < count; segment++) for (const vertex of [segment * 2, segment * 2 + 1]) {
    const name = vkey(edgePositions, vertex);
    if (!ends.has(name)) ends.set(name, []);
    ends.get(name).push(segment);
  }
  const chain = [seed], seen = new Set(chain), queue = [seed];
  while (queue.length) {
    const segment = queue.pop();
    for (const vertex of [segment * 2, segment * 2 + 1]) {
      for (const other of ends.get(vkey(edgePositions, vertex)) || []) {
        if (seen.has(other) || segmentFaces(edgePositions, other, byEdge) !== pair) continue;
        seen.add(other); chain.push(other); queue.push(other);
      }
    }
  }
  return chain;
}

// How many of the solid's edges a set of segments covers (distinct face pairs; a segment the topology does not know counts with its neighbours).
export function kernelEdgeCount(edgePositions, segments, byEdge) {
  return new Set(segments.map(segment => segmentFaces(edgePositions, segment, byEdge)).filter(Boolean)).size;
}
