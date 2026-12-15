// The model drawn faintly under a sketch: the edges of its solids where the surface folds (two faces meet at an angle), flattened onto
// the sketch plane. Plain data in and out, so it is testable without a browser.
//
// A kernel mesh gives every face its own copy of its corner vertices (a shelled box: 48 vertices for 28 triangles), so two faces
// that meet never share a vertex index. Edges are therefore matched by POSITION (welded to WELD metres), not by index; matching by
// index found only the edges inside one flat face, which never fold, and the underlay was always empty.

const WELD = 1e-7;      // 0.1 µm: far below any modelled size, far above float noise in the kernel's output
const FOLD = 0.82;      // cos(about 35°): faces meeting at a sharper angle than this draw their shared edge

// The plane's in-plane axes, the same way the sketch editor lays out u and v.
export function planeAxes(plane) {
  const n = plane.normal, r = Math.hypot(n[0], n[1]), own = plane.xDirection;      // xDirection: the horizontal the sketch was given (audit SK-004)
  const u = own ? own : Math.abs(n[2]) > 1 - 1e-9 ? [1, 0, 0] : [-n[1] / r, n[0] / r, 0];
  const v = [n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0]];
  return { u, v };
}

// The origin of a sketch on a picked face, the same one the kernel's plane gets: Plane from face (the face of one of this file's modules)
// defaults to origin "projected origin", the model origin projected onto the face plane, O = (P.n) n for the unit normal n and the clicked
// point P; Plane on face (numbers, an object that is not a module) puts the origin at the clicked point.
export function faceSketchOrigin(point, normal, module) {
  if (!module) return [...point];
  const length = Math.hypot(...normal) || 1, n = normal.map(c => c / length);
  const along = point[0] * n[0] + point[1] * n[1] + point[2] * n[2];
  return n.map(c => along * c);
}

export function underlayPath(meshes, plane, limit = 40000) {
  if (!plane || !meshes?.length) return { path: '', bounds: null, edges: 0 };
  const { u, v } = planeAxes(plane);
  const flat = p => { const d = [p[0] - plane.origin[0], p[1] - plane.origin[1], p[2] - plane.origin[2]]; return [d[0] * u[0] + d[1] * u[1] + d[2] * u[2], d[0] * v[0] + d[1] * v[1] + d[2] * v[2]]; };
  const parts = []; let count = 0, low = [Infinity, Infinity], high = [-Infinity, -Infinity];
  for (const mesh of meshes) {
    if (!mesh.vertices || !mesh.triangles) continue;
    const V = mesh.vertices, welded = new Map(), id = V.map(p => {
      const key = p.map(c => Math.round(c / WELD)).join(',');
      if (!welded.has(key)) welded.set(key, welded.size);
      return welded.get(key);
    });
    const normals = mesh.triangles.map(t => {
      const a = V[t[0]], b = V[t[1]], c = V[t[2]];
      const e = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], f = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      const x = [e[1] * f[2] - e[2] * f[1], e[2] * f[0] - e[0] * f[2], e[0] * f[1] - e[1] * f[0]], l = Math.hypot(...x) || 1;
      return [x[0] / l, x[1] / l, x[2] / l];
    });
    const seen = new Map();
    mesh.triangles.forEach((t, ti) => [[t[0], t[1]], [t[1], t[2]], [t[2], t[0]]].forEach(([a, b]) => {
      const ia = id[a], ib = id[b];
      if (ia === ib) return;                                    // a sliver edge that welds to a point
      const key = ia < ib ? `${ia},${ib}` : `${ib},${ia}`;
      if (!seen.has(key)) { seen.set(key, ti); return; }
      const other = normals[seen.get(key)], here = normals[ti];
      if (other[0] * here[0] + other[1] * here[1] + other[2] * here[2] < FOLD && count < limit) {
        count++;
        const p = flat(V[a]), q = flat(V[b]);
        parts.push(`M${p.join(' ')}L${q.join(' ')}`);
        low = [Math.min(low[0], p[0], q[0]), Math.min(low[1], p[1], q[1])]; high = [Math.max(high[0], p[0], q[0]), Math.max(high[1], p[1], q[1])];
      }
    }));
  }
  return { path: parts.join(''), bounds: parts.length ? [low, high] : null, edges: count };
}

const ON_PLANE = 2e-6;   // metres: a vertex this close to the sketch plane is on it

function welded(mesh) {
  const lookup = new Map();
  return mesh.vertices.map(p => {
    const key = p.map(c => Math.round(c / WELD)).join(',');
    if (!lookup.has(key)) lookup.set(key, lookup.size);
    return lookup.get(key);
  });
}

// The outline of the model as seen straight down onto the sketch plane: edges where one neighbouring face looks toward the plane's normal and the
// other away (the silhouette, which is the whole shape of a smooth part such as a fish), plus any open boundary. Returned as an SVG path in the plane's u, v.
const sideOf = value => (Math.abs(value) < 1e-12 ? 0 : Math.sign(value));   // a face seen edge-on counts as neither side
export function silhouettePath(meshes, plane, limit = 40000) {
  if (!plane || !meshes?.length) return '';
  const { u, v } = planeAxes(plane), n = plane.normal;
  const flat = p => { const d = [p[0] - plane.origin[0], p[1] - plane.origin[1], p[2] - plane.origin[2]]; return [d[0] * u[0] + d[1] * u[1] + d[2] * u[2], d[0] * v[0] + d[1] * v[1] + d[2] * v[2]]; };
  const parts = []; let count = 0;
  for (const mesh of meshes) {
    if (!mesh.vertices || !mesh.triangles) continue;
    const V = mesh.vertices, id = welded(mesh), facing = mesh.triangles.map(t => {
      const a = V[t[0]], b = V[t[1]], c = V[t[2]];
      const e = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], f = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      return (e[1] * f[2] - e[2] * f[1]) * n[0] + (e[2] * f[0] - e[0] * f[2]) * n[1] + (e[0] * f[1] - e[1] * f[0]) * n[2];
    });
    const seen = new Map();
    mesh.triangles.forEach((t, ti) => [[t[0], t[1]], [t[1], t[2]], [t[2], t[0]]].forEach(([a, b]) => {
      const ia = id[a], ib = id[b];
      if (ia === ib) return;
      const key = ia < ib ? `${ia},${ib}` : `${ib},${ia}`;
      if (!seen.has(key)) { seen.set(key, { ti, a, b }); return; }
      const first = seen.get(key); seen.set(key, null);
      if (first && sideOf(facing[first.ti]) * sideOf(facing[ti]) <= 0 && (sideOf(facing[first.ti]) || sideOf(facing[ti])) && count < limit) { count++; const p = flat(V[a]), q = flat(V[b]); parts.push(`M${p.join(' ')}L${q.join(' ')}`); }
    }));
  }
  return parts.join('');
}

// The boundary of the flat faces lying in the sketch plane (the face the sketch was started on, and any others level with it), as straight segments
// [[u1, v1], [u2, v2]] in the plane's own u, v. Collinear neighbours are joined, so a rectangular face gives four lines. A circular edge gives a ring of short ones.
export function faceBoundarySegments(meshes, plane) {
  if (!plane || !meshes?.length) return [];
  const { u, v } = planeAxes(plane), n = plane.normal;
  const distance = p => (p[0] - plane.origin[0]) * n[0] + (p[1] - plane.origin[1]) * n[1] + (p[2] - plane.origin[2]) * n[2];
  const flat = p => { const d = [p[0] - plane.origin[0], p[1] - plane.origin[1], p[2] - plane.origin[2]]; return [d[0] * u[0] + d[1] * u[1] + d[2] * u[2], d[0] * v[0] + d[1] * v[1] + d[2] * v[2]]; };
  const uses = new Map(), where = new Map();
  for (const mesh of meshes) {
    if (!mesh.vertices || !mesh.triangles) continue;
    const V = mesh.vertices, id = welded(mesh);
    for (const t of mesh.triangles) {
      if (!t.every(index => Math.abs(distance(V[index])) < ON_PLANE)) continue;
      [[t[0], t[1]], [t[1], t[2]], [t[2], t[0]]].forEach(([a, b]) => {
        const ia = id[a], ib = id[b];
        if (ia === ib) return;
        const key = ia < ib ? `${mesh.id}:${ia},${ib}` : `${mesh.id}:${ib},${ia}`;
        uses.set(key, (uses.get(key) || 0) + 1);
        where.set(key, [flat(V[a]), flat(V[b])]);
      });
    }
  }
  let segments = [...uses].filter(([, count]) => count === 1).map(([key]) => where.get(key));
  // join collinear end-to-end segments until nothing more joins
  const close = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-7;
  for (let changed = true; changed;) {
    changed = false;
    outer: for (let i = 0; i < segments.length; i++) {
      for (let j = i + 1; j < segments.length; j++) {
        const [a, b] = segments[i], [c, d] = segments[j];
        const pairs = [[a, b, c, d], [a, b, d, c], [b, a, c, d], [b, a, d, c]];   // [far end of i, shared, shared, far end of j]
        for (const [far, shared, other, end] of pairs) {
          if (!close(shared, other)) continue;
          const one = [shared[0] - far[0], shared[1] - far[1]], two = [end[0] - other[0], end[1] - other[1]];
          const cross = one[0] * two[1] - one[1] * two[0], dot = one[0] * two[0] + one[1] * two[1];
          if (Math.abs(cross) <= 1e-9 * Math.hypot(...one) * Math.hypot(...two) && dot > 0) {
            segments = segments.filter((_, index) => index !== i && index !== j).concat([[far, end]]);
            changed = true;
            break outer;
          }
        }
      }
    }
  }
  return segments;
}

// ---------------------------------------------------------------- snapping to the body under the sketch (hand build item 37)
// The segments of underlay/silhouette paths ("M u v L u v ..."), in the plane's u, v.
export function pathSegments(...paths) {
  const out = [];
  for (const path of paths) {
    if (!path) continue;
    let last = null;
    for (const [, op, u, v] of String(path).matchAll(/([ML])\s*(-?[\d.eE+-]+)[\s,]+(-?[\d.eE+-]+)/g)) {
      const p = [Number(u), Number(v)];
      if (op === 'L' && last) out.push([last, p]);
      last = p;
    }
  }
  return out;
}

// The corners of those outlines: ends where the outline turns by more than `turn` degrees, or where it does not simply run on (an end, a
// branch). A smooth curve made of many short pieces has no corners along it, so the snap does not stick at every facet.
export function outlineCorners(segments, turn = 15) {
  const key = p => `${Math.round(p[0] * 1e7)},${Math.round(p[1] * 1e7)}`, at = new Map();
  for (const [p, q] of segments) for (const [a, b] of [[p, q], [q, p]]) {
    const k = key(a);
    if (!at.has(k)) at.set(k, { p: a, out: [] });
    at.get(k).out.push([b[0] - a[0], b[1] - a[1]]);
  }
  const corners = [];
  for (const { p, out } of at.values()) {
    if (out.length !== 2) { corners.push(p); continue; }
    const [d, e] = out, cos = -(d[0] * e[0] + d[1] * e[1]) / ((Math.hypot(...d) * Math.hypot(...e)) || 1);
    if (cos < Math.cos(turn * Math.PI / 180)) corners.push(p);
  }
  return corners;
}

// Where a pointer at screen x, y snaps on the body's outline: a corner within `cornerPx`, else the nearest point of an outline segment within
// `edgePx`; null when nothing is that near. { at: [u, v], kind: 'corner' | 'edge' }.
export function underlaySnap(corners, segments, x, y, toScreen, cornerPx = 12, edgePx = 6) {
  let best = null, bestD = cornerPx;
  for (const p of corners) { const [sx, sy] = toScreen(p), d = Math.hypot(sx - x, sy - y); if (d < bestD) { best = p; bestD = d; } }
  if (best) return { at: best, kind: 'corner' };
  let edge = null, edgeD = edgePx;
  for (const [p, q] of segments) {
    const [ax, ay] = toScreen(p), [bx, by] = toScreen(q), dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
    const t = length2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length2)) : 0, d = Math.hypot(x - ax - t * dx, y - ay - t * dy);
    if (d < edgeD) { edgeD = d; edge = [p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])]; }
  }
  return edge ? { at: edge, kind: 'edge' } : null;
}

// The other sketches of the file, as the 3D view draws them (the mt-sketch-overlay event: 3D polylines), seen on this sketch's plane: each
// point projected onto the plane, as [u, v] in its own axes. Shown faint under the drawing, as SolidWorks shows the sketch below a parallel
// plane: pass 5 drew a loft's second profile on an offset plane with the first one nowhere to be seen. `skip`: the sketch being edited.
export function otherSketchLines(overlay, plane, skip = null) {
  if (!overlay?.sketches?.length || !plane?.normal) return [];
  const length = Math.hypot(...plane.normal) || 1, n = plane.normal.map(c => c / length), { u, v } = planeAxes({ normal: n, xDirection: plane.xDirection }), o = plane.origin || [0, 0, 0];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  return overlay.sketches.filter(row => row && row.name !== skip).flatMap(row => [...(row.lines || []), ...(row.construction || [])].filter(line => line?.length >= 2)
    .map(line => Object.assign(line.map(p => { const d = [p[0] - o[0], p[1] - o[1], p[2] - o[2]]; return [dot(d, u), dot(d, v)]; }), { from: row.name, ...(row.kind === 'sketch3d' ? { space: true } : {}) })));      // from: the sketch it is in (SK-080)
}
