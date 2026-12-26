// What a stroke drawn on the 3D view is (a spot, a circle, a line or an arrow) and which screen points of it are looked up on the model.
// Pure: points are [x, y] in screen pixels. The view turns the samples into places on faces (markSampler.js), the server into words (mark_words.py).

const SPOT_PX = 7;          // a press that hardly moved
const RIM = 16;

const gap = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const lengthOf = points => points.slice(1).reduce((sum, point, i) => sum + gap(points[i], point), 0);
const box = points => { const xs = points.map(p => p[0]), ys = points.map(p => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };

// `count` points evenly along the stroke, ends included
export function along(points, count) {
  const total = lengthOf(points);
  if (!total || count < 2) return points.slice(0, 1);
  const out = [points[0]], step = total / (count - 1);
  let walked = 0, next = step;
  for (let i = 1; i < points.length && out.length < count - 1; i += 1) {
    const size = gap(points[i - 1], points[i]);
    while (size && walked + size >= next && out.length < count - 1) {
      const t = (next - walked) / size;
      out.push([points[i - 1][0] + (points[i][0] - points[i - 1][0]) * t, points[i - 1][1] + (points[i][1] - points[i - 1][1]) * t]);
      next += step;
    }
    walked += size;
  }
  return [...out, points[points.length - 1]];
}

/** The shape of a stroke. `arrow`: the arrow button is down, so any drag is one. A loop that comes back near its start is a circle. */
export function shapeOf(points, { arrow = false } = {}) {
  const length = lengthOf(points), [x0, y0, x1, y1] = box(points);
  if (Math.max(x1 - x0, y1 - y0) < SPOT_PX) return 'spot';
  if (arrow) return 'arrow';
  const wide = Math.max(x1 - x0, y1 - y0), narrow = Math.min(x1 - x0, y1 - y0);
  return gap(points[0], points[points.length - 1]) < 0.3 * wide && narrow > 0.2 * wide && length > 2 * wide ? 'circle' : 'line';
}

/** { shape, centre, rim, inside } in screen points: the middle (an arrow's tip), what is measured, and what tells which bodies the mark covers. */
export function samplesOf(points, options) {
  const shape = shapeOf(points, options);
  if (shape === 'spot') return { shape, centre: points[0], rim: [], inside: [points[0]] };
  if (shape === 'circle') {
    const [x0, y0, x1, y1] = box(points), centre = [(x0 + x1) / 2, (y0 + y1) / 2], rim = along(points, RIM + 1).slice(0, RIM);
    const inside = [centre, ...[[0.2, 2], [0.4, 2], [0.6, 1], [0.8, 1]].flatMap(([part, every]) => rim.filter((_, i) => i % every === 0).map(p => [centre[0] + (p[0] - centre[0]) * part, centre[1] + (p[1] - centre[1]) * part]))];
    return { shape, centre, rim, inside };
  }
  const ends = [points[0], points[points.length - 1]];
  if (shape === 'arrow') return { shape, centre: ends[1], rim: ends, inside: [ends[1]] };
  const track = along(points, 9);
  return { shape, centre: track[4], rim: ends, inside: track };
}

/** The bodies under a mark, the most covered first: [{ body, share }]. One sample at the edge of a circle does not count; a small part inside it does. */
export function bodiesUnder(hits) {
  const found = new Map(), on = hits.filter(Boolean);
  for (const hit of on) found.set(hit.body, (found.get(hit.body) || 0) + 1);
  return [...found].map(([body, n]) => ({ body, share: n / on.length })).filter(row => row.share > 0.03).sort((a, b) => b.share - a.share);
}

/** What goes to the server for one body: { centre, direction, rim } in metres. The centre in a hole or off the body is the nearest sampled place on it. */
export function placesOn(body, { centre, rim, inside, screen }) {
  const onBody = hit => hit && hit.body === body;
  let middle = onBody(centre) ? centre : null;
  if (!middle) {
    const near = inside.map((hit, i) => ({ hit, gap: gap(screen.inside[i], screen.centre) })).filter(row => onBody(row.hit)).sort((a, b) => a.gap - b.gap)[0];
    middle = near?.hit || null;
  }
  return middle && { centre: middle.point, direction: middle.direction, rim: rim.filter(onBody).map(hit => hit.point) };
}
