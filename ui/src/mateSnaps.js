// The points of a flat face a mate's click lands on when it is close to one (gap audit AS-066, GAP-076, 2026-12-13): the middle of the face, the middle of
// a hole in it, its corners and the middles of its straight sides. A bush used to land 0.8 and 1.8 mm off the middle: wherever the mouse was.
// Pure: points are [x, y, z] in the mesh's own coordinates.
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const norm = a => Math.hypot(...a);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const key = p => p.map(c => Math.round(c * 1e7)).join(',');
const TURN = Math.cos(12 * Math.PI / 180);      // a sharper bend than this is a corner, a softer one the next piece of a curve

// The closed loops of a face's boundary, each a list of points in order. `boundary`: entityPick.faceTopology's half-edges, { a, b }.
export function boundaryLoops(boundary) {
  const next = new Map();
  for (const { a, b } of boundary?.values?.() || boundary || []) { const from = key(a); if (!next.has(from)) next.set(from, []); next.get(from).push({ a, b }); }
  const loops = [];
  for (const [start, list] of next) while (list.length) {
    const loop = [];
    for (let at = start, guard = 0; guard < 1e5; guard++) {
      const edge = next.get(at)?.pop();
      if (!edge) break;
      loop.push(edge.a); at = key(edge.b);
      if (at === start) break;
    }
    if (loop.length > 2) loops.push(loop);
  }
  return loops;
}

// A loop's straight sides and corners, or the circle it is: { corners, middles, centre, round, area }.
export function loopPoints(loop) {
  const size = loop.length, way = i => { const d = sub(loop[(i + 1) % size], loop[i]), n = norm(d) || 1; return [d[0] / n, d[1] / n, d[2] / n]; };
  const bends = [];
  for (let i = 0; i < size; i++) if (dot(way((i - 1 + size) % size), way(i)) < TURN) bends.push(i);
  // the middle of the outline's area, from a fan of triangles about its first point (the sign takes care of hollows)
  let total = [0, 0, 0];
  for (let i = 1; i + 1 < size; i++) { const n = cross(sub(loop[i], loop[0]), sub(loop[i + 1], loop[0])); total = [total[0] + n[0], total[1] + n[1], total[2] + n[2]]; }
  const area = norm(total) / 2, up = area > 0 ? total.map(c => c / (2 * area)) : [0, 0, 1];
  const centre = [0, 0, 0];
  for (let i = 1; i + 1 < size; i++) {
    const weight = dot(cross(sub(loop[i], loop[0]), sub(loop[i + 1], loop[0])), up) / 2 / (area || 1);
    for (let k = 0; k < 3; k++) centre[k] += weight * (loop[0][k] + loop[i][k] + loop[i + 1][k]) / 3;
  }
  const reach = loop.map(p => norm(sub(p, centre))), low = Math.min(...reach), high = Math.max(...reach);
  const round = size >= 8 && high - low < 0.02 * high;
  if (round) return { corners: [], middles: [], centre, round, area };
  const corners = bends.map(i => loop[i]), middles = [];
  for (let k = 0; k < bends.length; k++) {      // a run between two corners that is straight has a middle
    const from = bends[k], to = bends[(k + 1) % bends.length], a = loop[from], b = loop[to];
    let count = (to - from + size) % size || size, straight = norm(sub(b, a)) > 0;
    const along = straight ? sub(b, a).map(c => c / norm(sub(b, a))) : null;
    for (let i = 0; straight && i < count; i++) if (dot(way((from + i) % size), along) < 0.9999) straight = false;
    if (straight) middles.push(mid(a, b));
  }
  return { corners, middles, centre, round, area };
}

// [{ kind: 'centre' | 'hole' | 'corner' | 'middle', at }] of a face, its own middle first.
export function facePoints(boundary) {
  const found = boundaryLoops(boundary).map(loopPoints).sort((a, b) => b.area - a.area);
  if (!found.length) return [];
  const [outline, ...holes] = found;
  return [{ kind: 'centre', at: outline.centre }, ...holes.map(hole => ({ kind: 'hole', at: hole.centre })),
    ...found.flatMap(loop => [...loop.corners.map(at => ({ kind: 'corner', at })), ...loop.middles.map(at => ({ kind: 'middle', at }))])];
}

// The joint origins a body carries (its own file's, or added in the assembly): a click near one takes its point and its axis (gap audit AS-065).
// `place` turns model metres into the caller's coordinates; `way` stays in model axes.
export const originPlaces = (ports, place = at => at) => (ports || []).filter(port => port?.kind === 'joint' && Array.isArray(port.position) && Array.isArray(port.direction))
  .map(port => ({ kind: 'origin', name: port.name, at: place(port.position), way: port.direction }));

// The one of `points` nearest the cursor on screen, within `reach` pixels, or null. gap(at) is the distance in pixels. Of two drawn at one place (within
// a pixel) the one nearest the eye is taken: far(at).
export function nearestSnap(points, gap, reach = 12, far = null) {
  const near = (points || []).map(point => ({ point, off: gap(point.at) })).filter(row => row.off < reach);
  if (!near.length) return null;
  const least = Math.min(...near.map(row => row.off));
  if (!far) return near.find(row => row.off === least).point;
  return near.filter(row => row.off <= least + 1).reduce((best, row) => (far(row.point.at) < far(best.point.at) ? row : best)).point;
}

// The mates and joints whose click names a place, not only a face: the part is put there.
const PLACED = new Set(['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint', 'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'UniversalJoint', 'GeneralJoint', 'JointOrigin', 'OriginJoint']);
export const mateSnapFor = (className, port) => {
  const name = String(className || '').split('.').pop();
  return (PLACED.has(name) && /^(?:fromPoint|toPoint|at)$/.test(port)) || (name === 'Constrain' && /^(?:fromPoint|toPoint)$/.test(port)) ? 'mate' : null;
};
