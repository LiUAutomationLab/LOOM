import assert from 'node:assert/strict';
import { decodeMesh, readDifference, differenceNote, volumeText } from './src/previewDifference.js';

// a vertex set at origin [1, 2, 3] metres, grid 1e-7: whole numbers of the grid
const mesh = { o: [1, 2, 3], g: 1e-7, v: [0, 0, 0, 10000000, 0, 0, 0, 10000000, 0, 0, 0, 10000000], t: [0, 1, 2, 0, 3, 1] };
const decoded = decodeMesh(mesh);
assert.equal(decoded.index.length, 6);
assert.equal(decoded.positions.length, 12);
// model (x, y, z) is drawn at (x, z, -y)
assert.deepEqual([...decoded.positions.slice(0, 3)], [1, 3, -2]);
assert.deepEqual([...decoded.positions.slice(3, 6)], [2, 3, -2]);          // +1 m along x
assert.deepEqual([...decoded.positions.slice(6, 9)], [1, 3, -3]);          // +1 m along y goes to -z of the scene
assert.deepEqual([...decoded.positions.slice(9, 12)], [1, 4, -2]);         // +1 m along z goes up

// bad meshes are not drawn
assert.equal(decodeMesh(null), null);
assert.equal(decodeMesh({ ...mesh, t: [0, 1, 9] }), null);
assert.equal(decodeMesh({ ...mesh, v: [0, 0, 0] }), null);

// a reply that is not exact leaves the estimate alone
assert.equal(readDifference(null), null);
assert.equal(readDifference({ exact: false, why: 'too slow' }), null);

// exact and empty: nothing to draw, but exact (the estimate is taken away)
const empty = readDifference({ exact: true });
assert.deepEqual([empty.removed, empty.added, empty.removedVolume, empty.addedVolume], [null, null, 0, 0]);

// removed only
const hole = readDifference({ exact: true, removed: mesh, removed_volume: 5.6e-7 });
assert.ok(hole.removed && hole.added === null);
assert.equal(hole.removedVolume, 5.6e-7);
assert.equal(hole.addedVolume, 0);

// the note says the exact volumes in the document's units (three significant figures, whole numbers from 100 up)
assert.equal(volumeText(1.131e-6, 'mm'), '1,131 mm³');
assert.equal(volumeText(5.65e-8, 'mm'), '56.5 mm³');
assert.equal(volumeText(1.131e-6, 'cm'), '1.13 cm³');
assert.equal(volumeText(2.5e-3, 'm'), '0.00250 m³');
assert.equal(volumeText(16.387064e-6, 'in'), '1.00 in³');
assert.equal(differenceNote(hole, 'mm'), 'Preview: takes away 560 mm³');
assert.equal(differenceNote(hole, 'cm'), 'Preview: takes away 0.560 cm³');
const both = readDifference({ exact: true, removed: mesh, removed_volume: 1.131e-6, added: mesh, added_volume: 4e-5 });
assert.equal(differenceNote(both, 'mm'), 'Preview: takes away 1,131 mm³ · adds 40,000 mm³');
const wall = readDifference({ exact: true, removed: mesh, removed_volume: 5.6e-7, faces: mesh, face_count: 1 });   // a hole: the cylinder taken away, and its wall as a new face
assert.equal(wall.faceCount, 1); assert.ok(wall.faces.positions.length > 0);
assert.equal(differenceNote(wall, 'mm'), 'Preview: takes away 560 mm³ · 1 new face');
assert.equal(readDifference({ exact: true, removed: mesh, removed_volume: 5.6e-7 }).faces, null);
assert.equal(differenceNote(empty, 'mm'), null);       // exact but nothing changed: no note
assert.equal(differenceNote(null, 'mm'), null);
console.log('preview difference ok');
