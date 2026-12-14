// Where sketch shapes cross. Plain coordinates in, plain coordinates out, so this is testable without a sketch model.
// A shape is a line {k:'line', a, b} (a segment), a circle {k:'circle', c, r}, or an arc {k:'arc', c, r, from, sweep, dir}: it starts at angle
// `from`, turns `sweep` radians in direction `dir` (+1 counter-clockwise, -1 clockwise).

export const TAU = 2 * Math.PI;
const EPS = 1e-9;
export const mod = angle => ((angle % TAU) + TAU) % TAU;

export function arcShape(centre, start, end, clockwise) {
  const dir = clockwise ? -1 : 1, from = Math.atan2(start[1] - centre[1], start[0] - centre[0]), to = Math.atan2(end[1] - centre[1], end[0] - centre[0]);
  const sweep = mod(dir * (to - from));
  return { k: 'arc', c: centre, r: Math.hypot(start[0] - centre[0], start[1] - centre[1]), from, sweep: sweep < EPS ? TAU : sweep, dir };
}

// Where a point is along its shape: a fraction of the length for a line, an angle (how far round from the start) for an arc or circle.
export function param(shape, p) {
  if (shape.k === 'line') {
    const du = shape.b[0] - shape.a[0], dv = shape.b[1] - shape.a[1], length2 = du * du + dv * dv;
    return length2 ? ((p[0] - shape.a[0]) * du + (p[1] - shape.a[1]) * dv) / length2 : 0;
  }
  const angle = Math.atan2(p[1] - shape.c[1], p[0] - shape.c[0]);
  return shape.k === 'arc' ? mod(shape.dir * (angle - shape.from)) : mod(angle);
}

export function pointAtParam(shape, t) {
  if (shape.k === 'line') return [shape.a[0] + t * (shape.b[0] - shape.a[0]), shape.a[1] + t * (shape.b[1] - shape.a[1])];
  const angle = shape.k === 'arc' ? shape.from + shape.dir * t : t;
  return [shape.c[0] + shape.r * Math.cos(angle), shape.c[1] + shape.r * Math.sin(angle)];
}

// Is the point (known to be on the shape's carrier) within the shape's own extent?
function within(shape, p) {
  if (shape.k === 'circle') return true;
  const t = param(shape, p);
  if (shape.k === 'line') {     // a tangent line that ends at its touch point meets the circle at its end, give or take the solver's 1e-8 m
    const slack = EPS + 1e-7 / (Math.hypot(shape.b[0] - shape.a[0], shape.b[1] - shape.a[1]) || 1);
    return t >= -slack && t <= 1 + slack;
  }
  return t <= shape.sweep + 1e-7 || t >= TAU - 1e-7;
}

function lineLine(a, b) {     // the infinite line through `a` against the segment `b`
  const r = [a.b[0] - a.a[0], a.b[1] - a.a[1]], q = [b.b[0] - b.a[0], b.b[1] - b.a[1]], denominator = r[0] * q[1] - r[1] * q[0];
  if (Math.abs(denominator) < 1e-12) return [];
  const t = ((b.a[0] - a.a[0]) * q[1] - (b.a[1] - a.a[1]) * q[0]) / denominator;
  return [[a.a[0] + t * r[0], a.a[1] + t * r[1]]];
}

// How far a solved tangent may miss: the solver stops at about 1e-8 m, so a line held tangent to a circle sits a hair inside or outside
// it. Within this the touch counts as one crossing (the touch point), so Trim cuts a circle where a tangent line meets it (item 18).
const touchTolerance = radius => 1e-5 * radius + 1e-9;

function lineCircle(line, circle) {     // the infinite line against the full circle
  const d = [line.b[0] - line.a[0], line.b[1] - line.a[1]], length = Math.hypot(d[0], d[1]);
  if (length < 1e-9) return [];
  const along = ((circle.c[0] - line.a[0]) * d[0] + (circle.c[1] - line.a[1]) * d[1]) / (length * length);
  const foot = [line.a[0] + along * d[0], line.a[1] + along * d[1]], away = Math.hypot(foot[0] - circle.c[0], foot[1] - circle.c[1]);
  if (away > circle.r + touchTolerance(circle.r)) return [];
  if (away >= circle.r - touchTolerance(circle.r)) return [foot];      // tangent: the touch point
  const half = Math.sqrt(circle.r * circle.r - away * away) / length;
  return [[foot[0] - half * d[0], foot[1] - half * d[1]], [foot[0] + half * d[0], foot[1] + half * d[1]]];
}

function circleCircle(a, b) {     // two full circles
  const d = Math.hypot(b.c[0] - a.c[0], b.c[1] - a.c[1]);
  const slack = touchTolerance(Math.max(a.r, b.r));
  if (d < 1e-12 || d > a.r + b.r + slack || d < Math.abs(a.r - b.r) - slack) return [];
  const ux = (b.c[0] - a.c[0]) / d, uy = (b.c[1] - a.c[1]) / d;
  if (d > a.r + b.r - slack || d < Math.abs(a.r - b.r) + slack) {     // touching circles (outside or inside): the one touch point
    const side = d > a.r + b.r - slack || a.r >= b.r ? 1 : -1;
    return [[a.c[0] + side * a.r * ux, a.c[1] + side * a.r * uy]];
  }
  const along = (a.r * a.r - b.r * b.r + d * d) / (2 * d), h = Math.sqrt(Math.max(0, a.r * a.r - along * along));
  const mx = a.c[0] + along * ux, my = a.c[1] + along * uy;
  return [[mx - h * uy, my + h * ux], [mx + h * uy, my - h * ux]];
}

// Points on `own`'s whole carrier (the infinite line, or the full circle) where the shape `other` crosses it, `other` taken only
// over its own extent. A trim keeps the ones inside own's extent; an extend wants the ones beyond it.
export function carrierCrossings(own, other) {
  let points;
  if (own.k === 'line') points = other.k === 'line' ? lineLine(own, other) : lineCircle(own, other);
  else points = other.k === 'line' ? lineCircle(other, own) : circleCircle(own, other);
  return points.filter(point => within(other, point));
}
