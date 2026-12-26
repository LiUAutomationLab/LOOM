// SubD > Edit cage (surfacing gap 10): the cage read from a step's text, written back, a loop put in, creases and the mirror.
import assert from 'node:assert/strict';
import { boxCage, cageBindings, cageEdges, cageOf, edgeRing, flatGrid, gridBindings, gridNormals, gridOf, insertLoop, lineOf, mirrored, movePoints, openEdges, setCrease } from './src/subdCage.js';

const box = boxCage(0.06, 0.04, 0.03);
const module = { name: 'form', bindings: cageBindings(box) };
const read = cageOf(module);
assert.equal(read.editable, true);
assert.equal(read.points.length, 8);
assert.deepEqual(read.points[6].map(v => Number(v.toFixed(6))), [0.03, 0.02, 0.015]);
assert.deepEqual(read.quads, box.quads);
assert.match(module.bindings.points, /^\[Pick\(-30 mm, -20 mm, -15 mm\), /);
assert.deepEqual(Object.keys(module.bindings), ['points', 'faces'], 'a plain cage writes no creases, weights or mirror');
assert.equal(cageBindings({ ...setCrease(read, 0, 1, 0.5), written: ['creases', 'weights'] }).mirror, undefined);
assert.equal(cageBindings({ ...setCrease(read, 0, 1, 0), written: ['creases', 'weights'] }).weights, '[]', 'an emptied input is written empty, not left behind');

// a point worked out from a parameter cannot be dragged: the panel says why
const worked = cageOf({ name: 'f', bindings: { ...module.bindings, points: module.bindings.points.replace('Pick(-30 mm', 'Pick(inputs.width') } });
assert.equal(worked.editable, false);
assert.match(worked.reason, /worked out/);
assert.equal(cageOf({ name: 'f', bindings: { points: '[Pick(1 cm, 0 mm, 2 in)]', faces: '[0, 0, 0, 0]' } }).points[0][2], 0.0508);

// a loop through the edge 0-1 (along x) runs round four faces and adds four points, half way
const ring = edgeRing(box.quads, 0, 1);
assert.equal(ring.length, 4);
const looped = insertLoop(box, 0, 1);
assert.equal(looped.points.length, 12);
assert.equal(looped.quads.length, 10);
assert.equal(openEdges(looped).length, 0, 'still closed');
assert.ok(looped.points.slice(8).every(p => Math.abs(p[0]) < 1e-12), 'the new points sit half way, at x = 0');

// a crease: on, softened, off; a creased edge cut by a loop stays creased on both halves
let creased = setCrease(box, 0, 1, 1);
assert.deepEqual(creased.creases, [[0, 1]]);
assert.equal(creased.weights, null, 'all sharp: no weights written');
creased = setCrease(creased, 1, 0, 0.4);
assert.deepEqual(creased.weights, [0.4]);
assert.equal(cageEdges(creased).find(([a, b]) => a === 0 && b === 1)[2], 0.4);
assert.equal(insertLoop(creased, 0, 1).creases.length, 2);
assert.match(cageBindings(creased).weights, /\[0\.4\]/);
assert.equal(setCrease(creased, 0, 1, 0).creases.length, 0);

// mirror: a whole box has no row of points on the YZ plane; after a loop there it keeps the + half, open along the plane
assert.match(mirrored(box, 'YZ').problem, /not cut along the YZ plane|no side to keep/);
const half = mirrored(looped, 'YZ');
assert.ok(half.cage, half.problem);
assert.equal(half.cage.mirror, 'YZ');
assert.equal(half.cage.points.length, 8);
assert.equal(half.cage.quads.length, 5);
assert.ok(openEdges(half.cage).every(edge => edge.every(v => half.cage.points[v][0] === 0)));
assert.match(cageBindings(half.cage).mirror, /"YZ"/);

// with the mirror on, a point on the plane stays on it when dragged
const onPlane = half.cage.points.findIndex(p => p[0] === 0);
const dragged = movePoints(half.cage, [onPlane], [0.01, 0.002, 0]);
assert.equal(dragged.points[onPlane][0], 0);
assert.ok(Math.abs(dragged.points[onPlane][1] - half.cage.points[onPlane][1] - 0.002) < 1e-12);

// a control-point patch (gap 16): its grid as a cage, rows and columns, normals, and only its points written back
const patch = gridOf({ name: 'p', bindings: { ...gridBindings(flatGrid()), columns: '4' } });
assert.equal(patch.editable, true);
assert.deepEqual(patch.grid, { rows: 4, columns: 4 });
assert.equal(patch.quads.length, 9);
assert.deepEqual(lineOf(patch, 6, 'row'), [4, 5, 6, 7]);
assert.deepEqual(lineOf(patch, 6, 'column'), [2, 6, 10, 14]);
assert.ok(gridNormals(patch).every(n => Math.abs(Math.abs(n[2]) - 1) < 1e-9), 'a flat patch faces straight up or down');
const raised = movePoints(patch, lineOf(patch, 6, 'row'), [0, 0, 0.005]);
assert.deepEqual(Object.keys(gridBindings(raised)), ['points']);
assert.match(gridBindings(raised).points, /Pick\(-30 mm, -6\.667 mm, 5 mm\)/);
assert.equal(gridOf({ name: 'p', bindings: { ...gridBindings(flatGrid()), columns: '5' } }).editable, false);

console.log('subd cage ok');
