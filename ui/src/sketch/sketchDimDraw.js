// How a dimension is drawn, as a drawing: extension lines that start a little off the geometry and run a little past the dimension line, a dimension line
// with arrowheads at both ends (outside the ends when the line is too short to hold them), a leader with an arrowhead on a circle, an arc with arrowheads
// for an angle. Pure: everything is in screen pixels and the result is SVG path text, so it is tested without a browser (ui/test-sketch-dimdraw.mjs).

export const ARROW = 9, ARROW_HALF = 3, GAP = 3, OVERSHOOT = 5;
const num = value => Number(value.toFixed(2));
const at = (p, u, k) => [p[0] + u[0] * k, p[1] + u[1] * k];
const unit = (from, to) => { const dx = to[0] - from[0], dy = to[1] - from[1], l = Math.hypot(dx, dy); return l < 1e-9 ? [1, 0] : [dx / l, dy / l]; };
const move = p => `${num(p[0])} ${num(p[1])}`;
const segment = (a, b) => `M${move(a)}L${move(b)}`;

// A filled arrowhead whose tip is at `tip`, pointing along the unit vector `dir` (the way the line runs into the tip).
export function arrowPath(tip, dir, length = ARROW, half = ARROW_HALF) {
  const base = [tip[0] - dir[0] * length, tip[1] - dir[1] * length], side = [-dir[1] * half, dir[0] * half];
  return `M${move(tip)}L${move([base[0] + side[0], base[1] + side[1]])}L${move([base[0] - side[0], base[1] - side[1]])}Z`;
}

// A length between a and b, drawn on the dimension line a2-b2 (a2 is where a's extension line meets it).
// Returns { extensions: [path, path], line, arrows: [path, path], inside } where `inside` says whether the arrowheads sit between the extension lines.
// `flip`: the arrowheads the other way round from the automatic choice (a click on one, audit SK-058: `... at DU DV flip`).
export function bracketDimension(a, b, a2, b2, flip = false) {
  const extension = (from, to) => {
    const run = Math.hypot(to[0] - from[0], to[1] - from[1]);
    if (run < 1e-9) return '';
    const u = unit(from, to);
    return segment(at(from, u, Math.min(GAP, run * 0.4)), at(to, u, OVERSHOOT));
  };
  const span = Math.hypot(b2[0] - a2[0], b2[1] - a2[1]), u = unit(a2, b2), inside = (span >= 2 * ARROW + 6) !== Boolean(flip);
  const arrows = span < 1 ? [] : inside ? [arrowPath(a2, [-u[0], -u[1]]), arrowPath(b2, u)] : [arrowPath(a2, u), arrowPath(b2, [-u[0], -u[1]])];
  const tail = inside || span < 1 ? 0 : ARROW + 5;      // too short to hold the arrowheads: the line runs on past each end, the heads point in from outside
  return { extensions: [extension(a, a2), extension(b, b2)].filter(Boolean), line: segment(at(a2, u, -tail), at(b2, u, tail)), arrows, inside };
}

// A radius or diameter: the leader runs from the centre (for a diameter from the far side of the circle) out past the rim, with an arrowhead on the rim.
export function radialDimension(centre, rim, diameter = false, reach = 6) {
  const u = unit(centre, rim), far = diameter ? [2 * centre[0] - rim[0], 2 * centre[1] - rim[1]] : centre;
  return { line: segment(far, at(rim, u, reach)), arrows: [arrowPath(rim, u), ...(diameter ? [arrowPath(far, [-u[0], -u[1]])] : [])] };
}

// A distance square to a line (point to line, line to line): the guide between the two feet with an arrowhead at each end (`flip`: pointing in
// from outside, the guide running on past the feet, SK-058).
export function gapDimension(from, to, flip = false) {
  const span = Math.hypot(to[0] - from[0], to[1] - from[1]), u = unit(from, to);
  if (flip && span >= 1) return { line: segment(at(from, u, -(ARROW + 5)), at(to, u, ARROW + 5)), arrows: [arrowPath(from, u), arrowPath(to, [-u[0], -u[1]])] };
  return { line: segment(from, to), arrows: span < 2 * ARROW ? [] : [arrowPath(from, [-u[0], -u[1]]), arrowPath(to, u)] };
}

// An angle at `vertex` between the rays towards `a` and `b` (all screen px): an arc of radius `radius` over the measured angle, an arrowhead at each end,
// and the place for the value, just outside the middle of the arc. Returns null when a ray has no length.
export function angleArc(vertex, a, b, radius = 38, kind = 'corner') {
  const ua = unit(vertex, a), ub = unit(vertex, b);
  if (Math.hypot(a[0] - vertex[0], a[1] - vertex[1]) < 1 || Math.hypot(b[0] - vertex[0], b[1] - vertex[1]) < 1) return null;
  const from = Math.atan2(ua[1], ua[0]), to = Math.atan2(ub[1], ub[0]);
  let delta = to - from;
  while (delta > Math.PI) delta -= 2 * Math.PI;
  while (delta <= -Math.PI) delta += 2 * Math.PI;
  // Sketch Y points up and screen Y points down. Line angles are CCW modulo 180 degrees;
  // point angles keep the full CCW sweep, including a reflex angle.
  if (kind === 'angle' && delta > 0) delta -= Math.PI;
  if (kind === 'anglepts' && delta > 0) delta -= 2 * Math.PI;
  const sweep = delta > 0 ? 1 : 0, point = angle => [vertex[0] + radius * Math.cos(angle), vertex[1] + radius * Math.sin(angle)];
  const start = point(from), end = point(from + delta), middle = from + delta / 2, dir = delta > 0 ? 1 : -1;
  const tangent = angle => [-Math.sin(angle) * dir, Math.cos(angle) * dir];       // the way the arc runs, from start to end
  const tStart = tangent(from), tEnd = tangent(from + delta);
  return {
    path: `M${move(start)}A${radius} ${radius} 0 ${Math.abs(delta) > Math.PI ? 1 : 0} ${sweep} ${move(end)}`,
    arrows: Math.abs(delta) * radius < 2 * ARROW ? [] : [arrowPath(start, [-tStart[0], -tStart[1]]), arrowPath(end, tEnd)],
    label: point(middle).map((value, i) => value + (i === 0 ? Math.cos(middle) : Math.sin(middle)) * 16),
    sweep: Math.abs(delta),
  };
}
