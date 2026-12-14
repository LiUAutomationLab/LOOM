// The centre of the closed outline (a bore's circle, a polygon's corners) a point on a face sits in, for the hole tools: a click near the middle of a
// hexagonal boss or inside a round pad lands on its centre. Pure: segments are [[x,y,z],[x,y,z]] pairs as the edge lines draw them.
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const len = a => Math.hypot(a[0], a[1], a[2]);
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const same = (a, b, tol) => len(sub(a, b)) <= tol;

// Closed outlines among the segments, in any order and either way round: the chains of segments joined end to end where every corner joins exactly two
// segments. Returns each outline's corner points.
export function closedRuns(segments) {
  const scale = segments.reduce((m, s) => Math.max(m, len(sub(s[0], s[1]))), 0) || 1, cell = scale * 1e-3;
  const key = p => p.map(v => Math.round(v / cell)).join(',');
  const at = new Map();      // corner -> the segments that meet there
  segments.forEach((segment, index) => { for (const end of segment) { const k = key(end); if (!at.has(k)) at.set(k, []); at.get(k).push(index); } });
  const used = new Set(), runs = [];
  for (let start = 0; start < segments.length; start++) {
    if (used.has(start)) continue;
    const points = [], seen = [start];
    let current = start, from = key(segments[start][0]), ok = true;
    points.push(segments[start][0]);
    for (;;) {
      const [a, b] = segments[current], far = key(a) === from ? b : a;      // walk to the other end
      const farKey = key(far);
      const meet = at.get(farKey) || [];
      if (meet.length !== 2) { ok = false; break; }
      const next = meet.find(i => i !== current);
      if (next === start) break;
      if (seen.includes(next) || used.has(next)) { ok = false; break; }
      points.push(far); seen.push(next); from = farKey; current = next;
    }
    seen.forEach(i => used.add(i));
    if (ok && points.length >= 3) runs.push(points);
  }
  return runs;
}

function describe(points) {
  const n = points.length, centreOfMass = [0, 1, 2].map(k => points.reduce((sum, p) => sum + p[k], 0) / n);
  const normal = cross(sub(points[Math.floor(n / 3)], points[0]), sub(points[Math.floor(2 * n / 3)], points[0]));
  if (len(normal) < 1e-12) return null;
  const unit = normal.map(v => v / len(normal)), radii = points.map(p => len(sub(p, centreOfMass))), mean = radii.reduce((a, b) => a + b, 0) / n;
  const round = n >= 8 && radii.every(r => Math.abs(r - mean) < 0.03 * mean);
  return { centre: centreOfMass, radius: mean, normal: unit, round };
}

// The centre of the smallest closed outline the point is within `reach` of the middle of (and in the plane of), or null.
export function loopCentre(segments, point, reach) {
  let best = null;
  for (const points of closedRuns(segments)) {
    const loop = describe(points);
    if (!loop) continue;
    const off = sub(point, loop.centre), across = Math.abs(off[0] * loop.normal[0] + off[1] * loop.normal[1] + off[2] * loop.normal[2]);
    if (across > loop.radius * 0.05 + 1e-9) continue;      // another face's outline
    if (len(off) > Math.min(reach, loop.radius * 0.6)) continue;
    if (!best || loop.radius < best.radius) best = loop;
  }
  return best ? best.centre : null;
}
