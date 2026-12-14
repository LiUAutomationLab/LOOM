import assert from 'node:assert/strict';
import test from 'node:test';
import { buildIndex, query, worldBox, createMeshPickIndex, MIN_MESHES } from './src/pickIndex.js';

// a small deterministic generator, so a failure can be repeated
let seed = 12345;
const random = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };

// the slab test written out the plain way, as the reference
function hits(box, o, d) {
  let near = 0, far = Infinity;
  for (let a = 0; a < 3; a++) {
    if (Math.abs(d[a]) < 1e-300) { if (o[a] < box[a] || o[a] > box[3 + a]) return false; continue; }
    let t0 = (box[a] - o[a]) / d[a], t1 = (box[3 + a] - o[a]) / d[a];
    if (t0 > t1) [t0, t1] = [t1, t0];
    near = Math.max(near, t0); far = Math.min(far, t1);
    if (near > far) return false;
  }
  return true;
}
const unit = v => { const n = Math.hypot(...v); return v.map(x => x / n); };

test('the candidates are exactly the boxes a ray crosses (random boxes and rays)', () => {
  const count = 3000, boxes = new Float64Array(count * 6);
  for (let i = 0; i < count; i++) {
    const c = [random() * 100, random() * 100, random() * 100], s = [random() * 3, random() * 3, random() * 3];
    boxes.set([c[0], c[1], c[2], c[0] + s[0], c[1] + s[1], c[2] + s[2]], i * 6);
  }
  const index = buildIndex(boxes);
  let total = 0;
  for (let r = 0; r < 300; r++) {
    const o = [random() * 140 - 20, random() * 140 - 20, random() * 140 - 20], d = unit([random() - 0.5, random() - 0.5, random() - 0.5]);
    const want = []; for (let i = 0; i < count; i++) if (hits(boxes.subarray(i * 6, i * 6 + 6), o, d)) want.push(i);
    const got = query(index, { x: o[0], y: o[1], z: o[2] }, { x: d[0], y: d[1], z: d[2] }).sort((a, b) => a - b);
    assert.deepEqual(got, want, `ray ${r}`);
    total += got.length;
  }
  assert.ok(total / 300 < count * 0.1, 'a ray reaches a small part of the scene, not all of it');
});

test('rays along an axis, through an edge and starting inside a box', () => {
  const boxes = new Float64Array([0, 0, 0, 1, 1, 1, 5, 5, 5, 6, 6, 6, 0, 0, 5, 1, 1, 6]);
  const index = buildIndex(boxes);
  const run = (o, d) => query(index, { x: o[0], y: o[1], z: o[2] }, { x: d[0], y: d[1], z: d[2] }).sort();
  assert.deepEqual(run([0.5, 0.5, -3], [0, 0, 1]), [0, 2]);       // straight up through two boxes
  assert.deepEqual(run([0.5, 0.5, 0.5], [1, 0, 0]), [0]);          // from inside
  assert.deepEqual(run([2, 2, 2], [-1, 0, 0]), []);                // misses
  assert.deepEqual(run([0, 0, -1], [0, 0, 1]), [0, 2]);            // grazing the edge counts: the exact test decides
  assert.deepEqual(run([0.5, 0.5, 9], [0, 0, 1]), []);             // boxes behind the origin
});

test('no boxes, one box, boxes that are all the same', () => {
  assert.deepEqual(query(buildIndex(new Float64Array(0)), { x: 0, y: 0, z: 0 }, { x: 1, y: 0, z: 0 }), []);
  assert.deepEqual(query(buildIndex(new Float64Array([0, 0, 0, 1, 1, 1])), { x: -1, y: 0.5, z: 0.5 }, { x: 1, y: 0, z: 0 }), [0]);
  const same = new Float64Array(50 * 6); for (let i = 0; i < 50; i++) same.set([0, 0, 0, 1, 1, 1], i * 6);
  assert.equal(query(buildIndex(same), { x: -1, y: 0.5, z: 0.5 }, { x: 1, y: 0, z: 0 }).length, 50);
});

test('worldBox is the box of the transformed corners', () => {
  // rotation of 90 degrees about z (column-major) and a move by (10, 0, 0)
  const e = [0, 1, 0, 0, -1, 0, 0, 0, 0, 0, 1, 0, 10, 0, 0, 1];
  const box = worldBox([0, 0, 0], [2, 1, 3], e);
  assert.deepEqual(Array.from(box).map(v => Math.round(v * 1e9) / 1e9), [9, 0, 0, 10, 2, 3]);
});

// meshes as the index reads them
const mesh = (x, y, z, size = 1) => ({
  geometry: { boundingBox: { min: { x: 0, y: 0, z: 0 }, max: { x: size, y: size, z: size }, isEmpty: () => false } },
  matrixWorld: { elements: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1] },
});
const ray = (o, d) => ({ origin: { x: o[0], y: o[1], z: o[2] }, direction: { x: d[0], y: d[1], z: d[2] } });

test('a scene of meshes: only the meshes on the ray, in their own order', () => {
  const list = []; for (let i = 0; i < 40; i++) for (let j = 0; j < 40; j++) list.push(mesh(i * 3, j * 3, 0));
  const index = createMeshPickIndex();
  const found = index.candidates(list, ray([3.5, 6.5, 10], [0, 0, -1]));
  assert.deepEqual(found, [list[1 * 40 + 2]]);
  const wide = index.candidates(list, ray([-5, 0.5, 0.5], [1, 0, 0]));
  assert.equal(wide.length, 40);
  assert.deepEqual(wide, wide.slice().sort((a, b) => list.indexOf(a) - list.indexOf(b)));
});

test('a mesh that moved is found where it is now, and one that was added is found', () => {
  const list = []; for (let i = 0; i < MIN_MESHES + 30; i++) list.push(mesh(i * 3, 0, 0));
  const index = createMeshPickIndex();
  assert.equal(index.candidates(list, ray([0.5, 0.5, 5], [0, 0, -1])).length, 1);
  list[5].matrixWorld.elements[12] = 0.2;      // moved on top of the first one's column: same list object, new place (0.2 to 1.2 covers x = 0.5)
  assert.equal(index.candidates(list, ray([0.5, 0.5, 5], [0, 0, -1])).length, 2);
  assert.equal(index.candidates(list, ray([15.5, 0.5, 5], [0, 0, -1])).length, 0);
  list[7].geometry.boundingBox.max.z = 100;     // its geometry changed in place
  assert.equal(index.candidates(list, ray([21.5, 0.5, 50], [0, 0, -1])).length, 1);
  const more = [...list, mesh(500, 0, 0)];      // another list
  assert.equal(index.candidates(more, ray([500.5, 0.5, 5], [0, 0, -1])).length, 1);
});

test('few meshes are returned whole; a mesh with no box is always a candidate', () => {
  const few = [mesh(0, 0, 0), mesh(50, 0, 0)];
  assert.equal(createMeshPickIndex().candidates(few, ray([0.5, 0.5, 5], [0, 0, -1])), few);
  const many = []; for (let i = 0; i < MIN_MESHES + 5; i++) many.push(mesh(i * 3, 0, 0));
  many.push({ geometry: {}, matrixWorld: { elements: new Array(16).fill(0) } });
  const found = createMeshPickIndex().candidates(many, ray([0.5, 0.5, 5], [0, 0, -1]));
  assert.ok(found.includes(many.at(-1)) && found.length === 2);
});

test('a scene of 20000 bodies is answered from a small part of it', () => {
  const list = []; for (let i = 0; i < 20000; i++) list.push(mesh((i % 200) * 2, Math.floor(i / 200) * 2, (i % 7) * 2, 1));
  const index = createMeshPickIndex();
  index.candidates(list, ray([0.5, 0.5, 50], [0, 0, -1]));
  let reached = 0; const began = performance.now();
  for (let r = 0; r < 200; r++) reached += index.candidates(list, ray([(r % 100) * 4 + 0.5, (r % 97) + 0.5, 50], [0, 0, -1])).length;
  const each = (performance.now() - began) / 200;
  assert.ok(reached / 200 < 100, `about ${reached / 200} meshes per ray`);
  console.log(`# 20000 meshes: ${each.toFixed(2)} ms per query including the 20000 matrix checks, ${(reached / 200).toFixed(1)} candidates per ray`);
});
