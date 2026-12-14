import assert from 'node:assert/strict';
import { faceTriangleRange, edgeChain } from './src/pickHighlight.js';

// a box: six faces of two triangles each
const ends = [2, 4, 6, 8, 10, 12];
assert.deepEqual(faceTriangleRange(ends, 0), [0, 2]);
assert.deepEqual(faceTriangleRange(ends, 1), [0, 2]);
assert.deepEqual(faceTriangleRange(ends, 2), [2, 4]);
assert.deepEqual(faceTriangleRange(ends, 11), [10, 12]);
assert.equal(faceTriangleRange(ends, 12), null);
assert.equal(faceTriangleRange(undefined, 3), null);
// faces of unequal size
assert.deepEqual(faceTriangleRange([1, 9, 10], 5), [1, 9]);

// a square outline (4 segments meeting at right angles) plus a quarter arc of 3 segments joined to one end of a separate straight line
const seg = (...p) => p;
const square = [seg(0,0,0, 1,0,0), seg(1,0,0, 1,1,0), seg(1,1,0, 0,1,0), seg(0,1,0, 0,0,0)];
assert.deepEqual(edgeChain(square.flat(), 0).sort(), [0], 'right angles end an edge');
const arc = [], steps = 6;
for (let i = 0; i < steps; i++) {
  const a = i / steps * Math.PI / 2, b = (i + 1) / steps * Math.PI / 2;
  arc.push(seg(Math.cos(a), Math.sin(a), 5, Math.cos(b), Math.sin(b), 5));
}
assert.deepEqual(edgeChain(arc.flat(), 2).sort(), [0, 1, 2, 3, 4, 5], 'a smooth arc is one edge');
// three edges meeting at a point end the chain there
const fork = [seg(0,0,0, 1,0,0), seg(1,0,0, 2,0,0), seg(1,0,0, 1,1,0)];
assert.deepEqual(edgeChain(fork.flat(), 0), [0]);
assert.deepEqual(edgeChain([], 0), []);
console.log('pick highlight ok');

import { broadFaceNormal } from './src/pickHighlight.js';

// A 100 x 60 x 2 mm sheet as a mesh: every face has its own four corners (as the kernel's meshes do), two triangles each.
function sheetMesh(reverse = false) {
  const x = 100, y = 60, z = 2, faces = [
    [[0, 0, z], [x, 0, z], [x, y, z], [0, y, z]], [[0, y, 0], [x, y, 0], [x, 0, 0], [0, 0, 0]],   // top, bottom
    [[x, 0, 0], [x, y, 0], [x, y, z], [x, 0, z]], [[0, y, 0], [0, 0, 0], [0, 0, z], [0, y, z]],   // right, left
    [[0, 0, 0], [x, 0, 0], [x, 0, z], [0, 0, z]], [[x, y, 0], [0, y, 0], [0, y, z], [x, y, z]],   // front, back
  ];
  const positions = [], index = [];
  faces.forEach(face => { const base = positions.length / 3; face.forEach(p => positions.push(...p)); index.push(...(reverse ? [base, base + 2, base + 1, base, base + 3, base + 2] : [base, base + 1, base + 2, base, base + 2, base + 3])); });
  return { positions, index };
}

// a sheet edge bends toward the broad face beside it; corner edges and flat-face middles give none
{
  for (const reverse of [false, true]) {   // the winding of the triangles does not matter
    const { positions, index } = sheetMesh(reverse), centre = [50, 30, 1];
    assert.deepEqual(broadFaceNormal(positions, index, [100, 0, 2], [100, 60, 2], centre).map(c => Math.round(c) + 0), [0, 0, 1]);    // top edge of the right end
    assert.deepEqual(broadFaceNormal(positions, index, [100, 0, 0], [100, 60, 0], centre).map(c => Math.round(c) + 0), [0, 0, -1]);  // bottom edge of the right end
    assert.deepEqual(broadFaceNormal(positions, index, [0, 0, 2], [100, 0, 2], centre).map(c => Math.round(c) + 0), [0, 0, 1]);     // top edge along the front
    assert.equal(broadFaceNormal(positions, index, [100, 0, 0], [100, 0, 2], centre), null);   // a corner edge: two narrow end faces meet
    assert.equal(broadFaceNormal(positions, index, [10, 10, 2], [20, 10, 2], centre), null);   // inside a face: no edge there
  }
  assert.equal(broadFaceNormal([], null, [0, 0, 0], [1, 0, 0], [0, 0, 0]), null);
  assert.equal(broadFaceNormal([0, 0, 0], null, [0, 0, 0], [0, 0, 0], [0, 0, 0]), null);
}
// a curved sheet edge (a disc's rim, 200 short pieces): the arrow is judged against the whole edge, so a piece shorter than the sheet is thick still has one
{
  const sides = 200, radius = 50, z = 2, positions = [], index = [];
  const rim = (k, h) => [radius * Math.cos(2 * Math.PI * k / sides), radius * Math.sin(2 * Math.PI * k / sides), h];
  const add = points => { const base = positions.length / 3; points.forEach(p => positions.push(...p)); return base; };
  for (let k = 0; k < sides; k++) {
    let base = add([[0, 0, z], rim(k, z), rim(k + 1, z)]); index.push(base, base + 1, base + 2);                    // top fan
    base = add([[0, 0, 0], rim(k + 1, 0), rim(k, 0)]); index.push(base, base + 1, base + 2);                        // bottom fan
    base = add([rim(k, 0), rim(k + 1, 0), rim(k + 1, z), rim(k, z)]); index.push(base, base + 1, base + 2, base, base + 2, base + 3);   // side
  }
  const a = rim(0, z), b = rim(1, z), piece = Math.hypot(b[0] - a[0], b[1] - a[1]);
  assert.ok(piece < z, 'each piece of the rim is shorter than the sheet is thick');
  assert.equal(broadFaceNormal(positions, index, a, b, [0, 0, 1]), null);                                               // judged on the piece alone: no arrow
  assert.deepEqual(broadFaceNormal(positions, index, a, b, [0, 0, 1], 2 * Math.PI * radius).map(c => Math.round(c) + 0), [0, 0, 1]);   // against the whole rim: up
  assert.equal(broadFaceNormal(positions, index, rim(0, 0), rim(0, z), [0, 0, 1], z), null);                           // the seam across the thickness: none
}
console.log('pick highlight ok');
