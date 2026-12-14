// Audit SK-036 (2026-12-08): inference from the model's edges in a sketch on a face. The body's corners and edges already snapped
// (sketchUnderlay.underlaySnap), but SolidWorks also "wakes up" what the pointer passes over: hovering an edge of the model shows its
// midpoint (a straight edge) or its centre (a round one), and once woken these and the corners hovered give dotted inference lines, so a
// point can be lined up with a hole's centre or an edge's middle. The model's outline reaches the sketch as short segments (a circle is a
// run of them), so an edge is the run of joined segments that keep straight, or that keep on one circle.
// Pure, so it is tested without a browser.

export const WAKE_MAX = 8;      // the most recent points kept awake
const near = (a, b, tol) => Math.abs(a[0] - b[0]) < tol && Math.abs(a[1] - b[1]) < tol;
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
const len = v => Math.hypot(v[0], v[1]);

// The segment (its index) under the pointer (x, y px) within `px`, or -1.
export function segmentUnder(segments, x, y, toScreen, px = 6) {
  let best = -1, bestD = px;
  segments.forEach(([p, q], index) => {
    const [ax, ay] = toScreen(p), [bx, by] = toScreen(q), dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
    const t = length2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length2)) : 0, d = Math.hypot(x - ax - t * dx, y - ay - t * dy);
    if (d < bestD) { bestD = d; best = index; }
  });
  return best;
}

// The points of the run of joined segments that segment `index` belongs to, in order (chained through shared ends, at most 400).
function chainOf(segments, index, tol) {
  const used = new Set([index]), [p0, q0] = segments[index], points = [p0, q0];
  const grow = atEnd => {
    for (let guard = 0; guard < 400; guard++) {
      const tip = atEnd ? points[points.length - 1] : points[0];
      const next = segments.findIndex(([p, q], i) => !used.has(i) && (near(p, tip, tol) || near(q, tip, tol)));
      if (next < 0) return;
      used.add(next);
      const [p, q] = segments[next], other = near(p, tip, tol) ? q : p;
      if (atEnd) points.push(other); else points.unshift(other);
    }
  };
  grow(true); grow(false);
  return points;
}

// The circle through three points: { centre, radius } or null when they are in a line.
function circleThrough(a, b, c) {
  const d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]));
  if (Math.abs(d) < 1e-18) return null;
  const sq = p => p[0] * p[0] + p[1] * p[1];
  const centre = [(sq(a) * (b[1] - c[1]) + sq(b) * (c[1] - a[1]) + sq(c) * (a[1] - b[1])) / d, (sq(a) * (c[0] - b[0]) + sq(b) * (a[0] - c[0]) + sq(c) * (b[0] - a[0])) / d];
  return { centre, radius: len(sub(a, centre)) };
}

// What hovering segment `index` wakes: { kind: 'midpoint', at } for the straight run it is part of (the joined segments that keep its
// direction), { kind: 'centre', at } for a run of 5 or more segments that all lie on one circle, or null.
export function wakeOf(segments, index) {
  const segment = segments[index];
  if (!segment) return null;
  const size = len(sub(segment[1], segment[0]));
  if (!(size > 0)) return null;
  const tol = Math.max(1e-9, size * 1e-6);
  const chain = chainOf(segments, index, tol);
  if (chain.length >= 6) {      // round: every point on the circle through the first, the middle and the last
    const circle = circleThrough(chain[0], chain[Math.floor(chain.length / 2)], chain[chain.length - 1]) || circleThrough(chain[0], chain[Math.floor(chain.length / 3)], chain[Math.floor(2 * chain.length / 3)]);
    if (circle && circle.radius > 0 && chain.every(p => Math.abs(len(sub(p, circle.centre)) - circle.radius) < circle.radius * 0.02)) return { kind: 'centre', at: circle.centre };
  }
  // straight: the segment's own run of points that keep its direction (within half a degree)
  const dir = sub(segment[1], segment[0]), unit = [dir[0] / size, dir[1] / size];
  const onLine = p => Math.abs((p[0] - segment[0][0]) * unit[1] - (p[1] - segment[0][1]) * unit[0]) < Math.max(tol, size * 0.01);
  const at = chain.findIndex(p => near(p, segment[0], tol));
  let lo = at, hi = at;
  while (lo > 0 && onLine(chain[lo - 1])) lo--;
  while (hi < chain.length - 1 && onLine(chain[hi + 1])) hi++;
  const a = chain[lo], b = chain[hi];
  return { kind: 'midpoint', at: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] };
}

// The woken list with `point` ({ kind, at }) added (most recent last, no repeats, at most WAKE_MAX).
export function wake(list = [], point) {
  if (!point) return list;
  const rest = list.filter(row => !near(row.at, point.at, 1e-9));
  return [...rest, point].slice(-WAKE_MAX);
}

// The woken point under the pointer within `px`, or null: a snap to it.
export function wokenUnder(list, x, y, toScreen, px = 10) {
  let best = null, bestD = px;
  for (const row of list) { const [sx, sy] = toScreen(row.at), d = Math.hypot(sx - x, sy - y); if (d < bestD) { bestD = d; best = row; } }
  return best;
}
