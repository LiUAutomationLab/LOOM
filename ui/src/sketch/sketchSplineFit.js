// The curve a spline statement draws through its points, as the kernel draws it: a cubic with steady curvature, run by the chords between the points, its end
// directions those of the polynomial through the four points there (three when it has three). Trim uses it to keep a cut spline where it was (audit SK-033).
const leaving = rows => rows.slice(1).reduce((sum, [tj, y], j) => {      // the slope at the first of them of the polynomial through them
  const rest = rows.slice(1).filter((_, k) => k !== j);
  return sum + (y - rows[0][1]) / (tj - rows[0][0]) * rest.reduce((all, [tk]) => all * (rows[0][0] - tk) / (tj - tk), 1);
}, 0);
export function splineThrough(points) {
  const n = points.length, t = [0];
  for (let i = 1; i < n; i += 1) t.push(t[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
  const h = i => t[i + 1] - t[i], ways = [0, 1].map(k => {
    const p = i => points[i][k], slope = i => (p(i + 1) - p(i)) / h(i);
    if (n === 2) return [slope(0), slope(0)];
    const near = Math.min(4, n), first = leaving(Array.from({ length: near }, (_, i) => [t[i], p(i)])), last = leaving(Array.from({ length: near }, (_, i) => [t[n - 1 - i], p(n - 1 - i)]));
    const d = [first], up = [0], right = [first];
    for (let i = 1; i < n - 1; i += 1) {      // the tangents that give the same curvature on both sides of each point
      const a = 1 / h(i - 1), c = 1 / h(i), m = 2 * (a + c) - a * up[i - 1];
      up.push(c / m); right.push((3 * (slope(i - 1) * a + slope(i) * c) - a * right[i - 1]) / m);
    }
    d[n - 1] = last;
    for (let i = n - 2; i > 0; i -= 1) d[i] = right[i] - up[i] * d[i + 1];
    return d;
  });
  return { ends: t, at(s) {
    let low = 0, high = n - 2;
    while (low < high) { const mid = (low + high + 1) >> 1; if (t[mid] <= s) low = mid; else high = mid - 1; }
    const i = low, run = h(i), x = run ? (s - t[i]) / run : 0, xx = x * x, xxx = xx * x;
    return [0, 1].map(k => (2 * xxx - 3 * xx + 1) * points[i][k] + (xxx - 2 * xx + x) * run * ways[k][i] + (3 * xx - 2 * xxx) * points[i + 1][k] + (xxx - xx) * run * ways[k][i + 1]);
  } };
}
// A drawn outline with `times` points for each of its own, on the curve and not on the short lines between them.
export function finer(samples, times = 8) {
  const run = samples.filter((p, i) => !i || Math.hypot(p[0] - samples[i - 1][0], p[1] - samples[i - 1][1]) > 1e-12);
  if (run.length < 3) return run;
  const { ends, at } = splineThrough(run), out = [run[0]];
  for (let i = 1; i < run.length; i += 1) { for (let k = 1; k < times; k += 1) out.push(at(ends[i - 1] + (ends[i] - ends[i - 1]) * k / times)); out.push(run[i]); }
  return out;
}
export function offLine([x, y], line, from = 0) {      // how far from a line of short pieces, and the piece it is nearest
  let best = Infinity, near = from;
  for (let i = 1; i < line.length; i += 1) {
    const [a, b] = line[i - 1], c = line[i][0] - a, d = line[i][1] - b, long = c * c + d * d, s = long ? Math.max(0, Math.min(1, ((x - a) * c + (y - b) * d) / long)) : 0, gap = Math.hypot(x - a - s * c, y - b - s * d);
    if (gap < best) { best = gap; near = i; }
  }
  return [best, near];
}
// How far the curve through `points` strays from `outline`, for each run between two points.
export function strays(points, outline) {
  const { ends, at } = splineThrough(points);
  return ends.slice(1).map((end, i) => Math.max(...[1, 2, 3, 4, 5, 6, 7].map(k => offLine(at(ends[i] + (end - ends[i]) * k / 8), outline)[0])));
}
