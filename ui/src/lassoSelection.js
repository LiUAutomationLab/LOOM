// Screen coordinates. Touching the boundary counts for both selection modes.
const turn = (a, b, p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]);
function onSegment(a, b, p) {
  return Math.abs(turn(a, b, p)) < 1e-7 && p[0] >= Math.min(a[0], b[0]) && p[0] <= Math.max(a[0], b[0])
    && p[1] >= Math.min(a[1], b[1]) && p[1] <= Math.max(a[1], b[1]);
}
function inside(p, loop) {
  let hit = false;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
    const a = loop[j], b = loop[i];
    if (onSegment(a, b, p)) return true;
    if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1])) hit = !hit;
  }
  return hit;
}
export function lassoSelects(loop, vertices, indices, crossing) {
  if (loop.length < 3 || vertices.length < 3) return false;
  const enclosed = vertices.map(p => inside(p, loop));
  if (crossing && enclosed.some(Boolean)) return true;
  if (!crossing && enclosed.some(value => !value)) return false;
  const count = indices?.length ?? vertices.length;
  for (let i = 0; i + 2 < count; i += 3) {
    const tri = [0, 1, 2].map(offset => vertices[indices ? indices[i + offset] : i + offset]);
    if (crossing && Math.abs(turn(...tri)) > 1e-7 && inside(loop[0], tri)) return true;
    for (let side = 0; side < 3; side++) {
      const a = tri[side], b = tri[(side + 1) % 3];
      for (let j = 0; j < loop.length; j++) {
        const c = loop[j], d = loop[(j + 1) % loop.length];
        if (turn(a, b, c) * turn(a, b, d) < 0 && turn(c, d, a) * turn(c, d, b) < 0) return crossing;
        if (crossing && (onSegment(a, b, c) || onSegment(a, b, d))) return true;
      }
    }
  }
  return !crossing;
}
