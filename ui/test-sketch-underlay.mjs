import assert from 'node:assert/strict';
import { underlayPath } from './src/sketch/sketchUnderlay.js';

// A unit cube the way the kernel sends it: every face has its own four corner vertices (24 vertices, 12 triangles), so faces that
// meet share positions but never vertex indices. Matching edges by index found nothing and the sketch underlay was always empty (B14).
function cube(size = 1, at = [0, 0, 0]) {
  const vertices = [], triangles = [];
  const faces = [
    [[0, 0, 0], [0, 1, 0], [1, 1, 0], [1, 0, 0]], [[0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]],
    [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], [[0, 1, 0], [0, 1, 1], [1, 1, 1], [1, 1, 0]],
    [[0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0]], [[1, 0, 0], [1, 1, 0], [1, 1, 1], [1, 0, 1]],
  ];
  for (const quad of faces) {
    const base = vertices.length;
    quad.forEach(p => vertices.push(p.map((c, i) => at[i] + c * size)));
    triangles.push([base, base + 1, base + 2], [base, base + 2, base + 3]);
  }
  return { vertices, triangles };
}
const segments = path => (path.match(/M/g) || []).length;

const top = { origin: [0, 0, 0], normal: [0, 0, 1] };
const one = underlayPath([cube()], top);
assert.equal(one.edges, 12, 'a cube folds along all 12 of its edges, though no two faces share a vertex index');
assert.equal(segments(one.path), 12);
assert.deepEqual(one.bounds, [[0, 0], [1, 1]], 'seen from above it covers its footprint');

// the diagonals inside each flat face are not folds
assert.ok(!/M0 0L1 1|M1 1L0 0/.test(one.path), 'no face diagonal is drawn');

// a front plane (XZ, normal -Y) lays x along u and z along v, as the sketch does
const front = underlayPath([cube(0.5, [0.2, 0.1, 0.3])], { origin: [0, 0.11, 0], normal: [0, -1, 0] });
assert.deepEqual(front.bounds.map(p => p.map(c => Math.round(c * 1e9) / 1e9)), [[0.2, 0.3], [0.7, 0.8]]);

// float noise in the kernel's output still welds
const noisy = cube(); noisy.vertices = noisy.vertices.map((p, i) => p.map(c => c + (i % 3) * 1e-12));
assert.equal(underlayPath([noisy], top).edges, 12);

// nothing to draw: no plane, no meshes, a mesh without triangles
assert.deepEqual(underlayPath([], top), { path: '', bounds: null, edges: 0 });
assert.equal(underlayPath([cube()], null).path, '');
assert.equal(underlayPath([{ vertices: [[0, 0, 0]] }], top).edges, 0);

// the limit holds
assert.equal(underlayPath([cube(), cube(1, [2, 0, 0])], top, 5).edges, 5);

console.log('sketch underlay ok');
