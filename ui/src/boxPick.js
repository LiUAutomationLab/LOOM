// Box select in the 3D view when a pick mode (Faces, Edges, Corners, All) is on: what is inside the rectangle, by the pick mode, in screen pixels.
// Window box (dragged left to right): only things wholly inside. Crossing box (right to left): anything inside or touched by the rectangle.
export const rectOf = (a, b) => ({ x0: Math.min(a[0], b[0]), y0: Math.min(a[1], b[1]), x1: Math.max(a[0], b[0]), y1: Math.max(a[1], b[1]) });
export const inRect = (p, r) => p[0] >= r.x0 && p[0] <= r.x1 && p[1] >= r.y0 && p[1] <= r.y1;

// Whether the segment a-b touches the rectangle (Liang-Barsky clip).
export function segmentTouchesRect(a, b, r) {
  let t0 = 0, t1 = 1;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  for (const [p, q] of [[-dx, a[0] - r.x0], [dx, r.x1 - a[0]], [-dy, a[1] - r.y0], [dy, r.y1 - a[1]]]) {
    if (p === 0) { if (q < 0) return false; continue; }
    const t = q / p;
    if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  }
  return true;
}

// A corner is picked when its screen point is in the box (window or crossing alike).
export const pointSelected = (p, r) => inRect(p, r);

// An edge is a chain of screen segments [[a, b], ...]. Window: every end inside. Crossing: any segment touches the box.
export function chainSelected(segments, r, crossing) {
  if (!segments.length) return false;
  return crossing ? segments.some(([a, b]) => segmentTouchesRect(a, b, r)) : segments.every(([a, b]) => inRect(a, r) && inRect(b, r));
}

// A face is a list of screen triangles [[a, b, c], ...]. Window: every corner inside. Crossing: any triangle edge touches the box, or the box lies inside a triangle.
export function triangleSetSelected(triangles, r, crossing) {
  if (!triangles.length) return false;
  if (!crossing) return triangles.every(t => t.every(p => inRect(p, r)));
  const centre = [(r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2];
  return triangles.some(t => t.some((p, i) => segmentTouchesRect(p, t[(i + 1) % 3], r)) || insideTriangle(centre, t));
}
function insideTriangle(p, [a, b, c]) {
  const side = (u, v) => (v[0] - u[0]) * (p[1] - u[1]) - (v[1] - u[1]) * (p[0] - u[0]);
  const d1 = side(a, b), d2 = side(b, c), d3 = side(c, a);
  return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
}

// Which kinds the box takes for a pick mode.
export const boxKinds = mode => mode === 'face' ? ['face'] : mode === 'edge' ? ['edge'] : mode === 'vertex' ? ['vertex'] : mode === 'all' ? ['vertex', 'edge', 'face'] : [];
