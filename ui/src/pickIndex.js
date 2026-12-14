// A spatial index for picking in the 3D view: which solids can a ray possibly hit?
//
// three.js tests a ray against every mesh in turn (its bounding sphere first, then every triangle of the ones the sphere lets through). With thousands
// of bodies that is thousands of matrix transforms for each pointer move, and a triangle loop for every body whose sphere the ray touches. This keeps a
// bounding volume hierarchy over the bodies' boxes in world space and answers with the few meshes whose box the ray crosses; three.js then does the exact
// test on those only. It never decides a hit itself, so it cannot change what is picked: a body it leaves out has a box the ray does not touch.
//
// Plain numbers only (no three.js import), so it runs in node:test. A mesh is read through `geometry.boundingBox` ({min, max}) and `matrixWorld.elements`
// (column-major 4x4), a ray through `origin` and `direction` ({x, y, z}).

const LEAF = 4;            // boxes in a leaf
export const MIN_MESHES = 120;   // below this the plain loop is as fast and there is nothing to keep up to date

// The world-space box of a local box under a column-major 4x4 matrix (the tight box of the eight transformed corners, by the usual per-axis sums).
export function worldBox(min, max, e, out = new Float64Array(6)) {
  for (let axis = 0; axis < 3; axis++) {
    let lo = e[12 + axis], hi = e[12 + axis];
    for (let k = 0; k < 3; k++) {
      const a = e[k * 4 + axis] * min[k], b = e[k * 4 + axis] * max[k];
      lo += Math.min(a, b); hi += Math.max(a, b);
    }
    out[axis] = lo; out[3 + axis] = hi;
  }
  return out;
}

// Build over `boxes` (Float64Array, six numbers per box: min xyz then max xyz). Returns the hierarchy.
export function buildIndex(boxes) {
  const count = boxes.length / 6, order = new Int32Array(count);
  for (let i = 0; i < count; i++) order[i] = i;
  const capacity = Math.max(1, count * 2);
  const bounds = new Float64Array(capacity * 6), left = new Int32Array(capacity).fill(-1), right = new Int32Array(capacity).fill(-1),
    start = new Int32Array(capacity), size = new Int32Array(capacity);
  let nodes = 0;
  const centre = (box, axis) => { const c = boxes[box * 6 + axis] + boxes[box * 6 + 3 + axis]; return Number.isFinite(c) ? c : 0; };   // a box with no limits sorts in the middle
  const make = (from, to) => {
    const node = nodes++;
    let lox = Infinity, loy = Infinity, loz = Infinity, hix = -Infinity, hiy = -Infinity, hiz = -Infinity;
    for (let i = from; i < to; i++) {
      const b = order[i] * 6;
      lox = Math.min(lox, boxes[b]); loy = Math.min(loy, boxes[b + 1]); loz = Math.min(loz, boxes[b + 2]);
      hix = Math.max(hix, boxes[b + 3]); hiy = Math.max(hiy, boxes[b + 4]); hiz = Math.max(hiz, boxes[b + 5]);
    }
    bounds.set([lox, loy, loz, hix, hiy, hiz], node * 6);
    start[node] = from; size[node] = to - from;
    if (to - from <= LEAF) return node;
    // split at the middle box along the axis the boxes' centres spread most
    let axis = 0, best = -1;
    for (let a = 0; a < 3; a++) {
      let lo = Infinity, hi = -Infinity;
      for (let i = from; i < to; i++) { const c = centre(order[i], a); if (c < lo) lo = c; if (c > hi) hi = c; }
      if (hi - lo > best) { best = hi - lo; axis = a; }
    }
    const slice = Array.from(order.subarray(from, to)).sort((p, q) => centre(p, axis) - centre(q, axis));
    order.set(slice, from);
    const middle = (from + to) >> 1;
    const l = make(from, middle), r = make(middle, to);
    left[node] = l; right[node] = r; size[node] = 0;     // an inner node has no boxes of its own
    return node;
  };
  if (count) make(0, count);
  return { boxes, order, bounds, left, right, start, size, count };
}

// Does the ray cross the box (six numbers at `offset` in `b`)? Slab test; an axis the ray runs parallel to must have the origin between the planes.
function crosses(b, offset, ox, oy, oz, dx, dy, dz, far) {
  let near = 0, last = far;
  for (let axis = 0; axis < 3; axis++) {
    const o = axis === 0 ? ox : axis === 1 ? oy : oz, d = axis === 0 ? dx : axis === 1 ? dy : dz;
    const lo = b[offset + axis], hi = b[offset + 3 + axis];
    if (Math.abs(d) < 1e-300) { if (o < lo || o > hi) return false; continue; }
    let t0 = (lo - o) / d, t1 = (hi - o) / d;
    if (t0 > t1) { const swap = t0; t0 = t1; t1 = swap; }
    if (t0 > near) near = t0;
    if (t1 < last) last = t1;
    if (near > last) return false;
  }
  return true;
}

// The indices of the boxes the ray crosses between distance 0 and `far` (any order).
export function query(index, origin, direction, far = Infinity) {
  const found = [];
  if (!index.count) return found;
  const { boxes, order, bounds, left, right, start, size } = index;
  const ox = origin.x, oy = origin.y, oz = origin.z, dx = direction.x, dy = direction.y, dz = direction.z;
  const stack = [0];
  while (stack.length) {
    const node = stack.pop();
    if (!crosses(bounds, node * 6, ox, oy, oz, dx, dy, dz, far)) continue;
    if (left[node] < 0) {
      for (let i = start[node], end = start[node] + size[node]; i < end; i++) {
        const box = order[i];
        if (crosses(boxes, box * 6, ox, oy, oz, dx, dy, dz, far)) found.push(box);
      }
    } else { stack.push(right[node], left[node]); }
  }
  return found;
}

// The index for a scene's meshes, kept in step with them. `candidates(meshes, ray)` returns the meshes the ray can hit, in their original order. It rebuilds when
// the list of meshes is another one, or a mesh has moved (its matrix or its geometry's box differs from what was indexed: 22 numbers compared per mesh, far
// cheaper than the ray test it replaces). Fewer than MIN_MESHES meshes are returned whole.
export function createMeshPickIndex() {
  let meshes = null, snapshot = null, index = null;
  const STRIDE = 22;      // per mesh: the 16 matrix numbers, then the geometry box's six (NaN when there is none)
  const slack = value => value * 1e-6 + 1e-9;
  const sameMatrix = (mesh, i) => {
    const e = mesh.matrixWorld?.elements; if (!e) return false;
    for (let k = 0; k < 16; k++) if (e[k] !== snapshot[i * STRIDE + k]) return false;
    const box = mesh.geometry?.boundingBox, at = i * STRIDE + 16;
    if (!box) return Number.isNaN(snapshot[at]);
    return box.min.x === snapshot[at] && box.min.y === snapshot[at + 1] && box.min.z === snapshot[at + 2]
      && box.max.x === snapshot[at + 3] && box.max.y === snapshot[at + 4] && box.max.z === snapshot[at + 5];
  };
  const rebuild = list => {
    const boxes = new Float64Array(list.length * 6), copy = new Float64Array(list.length * STRIDE).fill(NaN);
    list.forEach((mesh, i) => {
      const geometry = mesh.geometry;
      if (geometry && !geometry.boundingBox && geometry.computeBoundingBox) geometry.computeBoundingBox();
      const box = geometry?.boundingBox, e = mesh.matrixWorld?.elements;
      if (e) for (let k = 0; k < 16; k++) copy[i * STRIDE + k] = e[k];
      if (box) copy.set([box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z], i * STRIDE + 16);
      if (box && e && !box.isEmpty?.()) {
        const world = worldBox([box.min.x, box.min.y, box.min.z], [box.max.x, box.max.y, box.max.z], e);
        for (let a = 0; a < 3; a++) { const pad = slack(Math.abs(world[a]) + Math.abs(world[3 + a])); boxes[i * 6 + a] = world[a] - pad; boxes[i * 6 + 3 + a] = world[3 + a] + pad; }
      } else {      // no box to trust (empty geometry, or not a mesh the index understands): it is always a candidate
        boxes.set([-Infinity, -Infinity, -Infinity, Infinity, Infinity, Infinity], i * 6);
      }
    });
    meshes = list; snapshot = copy; index = buildIndex(boxes);
  };
  return {
    candidates(list, ray, far = Infinity) {
      if (list.length < MIN_MESHES) return list;
      let fresh = list === meshes;
      if (fresh) for (let i = 0; i < list.length; i++) if (!sameMatrix(list[i], i)) { fresh = false; break; }
      if (!fresh) rebuild(list);
      return query(index, ray.origin, ray.direction, far).sort((a, b) => a - b).map(i => list[i]);
    },
  };
}
