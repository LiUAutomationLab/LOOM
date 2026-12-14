import assert from 'node:assert/strict';
import test from 'node:test';
import { withoutSame, boxOfRows, columnGrid, insideIntervals, subtractIntervals, removedMaterial, rowFaces, newFaces } from './src/previewDiff.js';

// a box row [x0,x1] x [y0,y1] x [z0,z1] with 6 faces of 2 triangles
function box(id, [x0, x1], [y0, y1], [z0, z1]) {
  const v = [[x0,y0,z0],[x1,y0,z0],[x1,y1,z0],[x0,y1,z0],[x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1]];
  const quads = [[0,4,7,3],[1,2,6,5],[0,1,5,4],[3,7,6,2],[0,3,2,1],[4,5,6,7]], triangles = [];
  for (const q of quads) triangles.push([q[0], q[1], q[2]], [q[0], q[2], q[3]]);
  return { id, vertices: v, triangles, face_ends: [2, 4, 6, 8, 10, 12] };
}

test('the box of rows and the column grid run along the shortest axis', () => {
  const rows = [box('a', [0, 0.1], [0, 0.2], [0, 0.01])];
  assert.deepEqual(boxOfRows(rows), { min: [0, 0, 0], max: [0.1, 0.2, 0.01] });
  const grid = columnGrid(boxOfRows(rows), 40);
  assert.equal(grid.axis, 2);
  assert.equal(boxOfRows([]), null);
});

test('a solid is inside along its thickness in every column', () => {
  const rows = [box('a', [0, 0.1], [0, 0.1], [0, 0.02])], grid = columnGrid(boxOfRows(rows), 10), inside = insideIntervals(rows, grid);
  assert.equal(inside.size, grid.nu * grid.nv);
  for (const pieces of inside.values()) { assert.equal(pieces.length, 1); assert.ok(Math.abs(pieces[0][0]) < 1e-9 && Math.abs(pieces[0][1] - 0.02) < 1e-9); }
});

test('intervals subtract', () => {
  assert.deepEqual(subtractIntervals([[0, 10]], [[2, 4], [6, 8]]), [[0, 2], [4, 6], [8, 10]]);
  assert.deepEqual(subtractIntervals([[0, 10]], []), [[0, 10]]);
  assert.deepEqual(subtractIntervals([[0, 10]], [[-5, 20]]), []);
});

test('the material a cut took away: half a block is half its volume', () => {
  const before = [box('a', [0, 0.1], [0, 0.1], [0, 0.02])], after = [box('a', [0, 0.05], [0, 0.1], [0, 0.02])];
  const cut = removedMaterial(before, after, { count: 40 });
  assert.ok(Math.abs(cut.volume - 0.05 * 0.1 * 0.02) / (0.05 * 0.1 * 0.02) < 0.06, `volume ${cut.volume}`);
  assert.ok(cut.columns.length > 0);
  assert.equal(removedMaterial(before, before, { count: 40 }), null);   // nothing changed: nothing to show
});

test('a cut that leaves two pieces still counts the gap once', () => {
  const before = [box('a', [0, 0.1], [0, 0.1], [0, 0.02])], after = [box('l', [0, 0.04], [0, 0.1], [0, 0.02]), box('r', [0.06, 0.1], [0, 0.1], [0, 0.02])];
  const cut = removedMaterial(before, after, { count: 50 });
  assert.ok(Math.abs(cut.volume - 0.02 * 0.1 * 0.02) / (0.02 * 0.1 * 0.02) < 0.1, `volume ${cut.volume}`);
});

test('new faces: the same box has none, a shortened box has one new end', () => {
  const a = box('a', [0, 0.1], [0, 0.1], [0, 0.02]);
  assert.equal(rowFaces(a).length, 6);
  assert.equal(newFaces([a], [a]).size, 0);
  const shorter = box('a', [0, 0.05], [0, 0.1], [0, 0.02]), fresh = newFaces([a], [shorter]).get('a');
  // the +x end moved: it is a new face; the four sides got shorter, so they changed too
  assert.ok(fresh.length >= 1);
  const ranges = fresh.map(f => f.start);
  assert.ok(ranges.includes(2));   // face 1 is the +x end (triangles 2 to 4)
});

test("unchanged bodies are left out so a small cut in a big model keeps fine columns", () => {
  const far = box("far", [5, 6], [5, 6], [5, 6]), before = [far, box("a", [0, 0.1], [0, 0.1], [0, 0.02])], after = [far, box("a", [0, 0.05], [0, 0.1], [0, 0.02])];
  assert.equal(withoutSame(before, after).map(rows => rows.length).join(), "1,1");
  const cut = removedMaterial(before, after, { count: 40 });
  assert.ok(Math.abs(cut.volume - 0.0001) / 0.0001 < 0.06, `volume ${cut.volume}`);
});

test("overlapping bodies are united, not paired up across each other", () => {
  const a = box("a", [0, 0.1], [0, 0.1], [0, 0.04]), b = box("b", [0, 0.1], [0, 0.1], [0.02, 0.06]), grid = columnGrid(boxOfRows([a, b]), 10), inside = insideIntervals([a, b], grid);
  for (const pieces of inside.values()) { assert.equal(pieces.length, 1); assert.ok(Math.abs(pieces[0][1] - 0.06) < 1e-9); }
  const cut = removedMaterial([a, b], [a], { count: 10 });
  assert.ok(Math.abs(cut.volume - 0.1 * 0.1 * 0.02) / (0.1 * 0.1 * 0.02) < 0.05);
});
