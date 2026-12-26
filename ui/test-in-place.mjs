// A part edited in its place in the assembly (gap audit 2026-12-13): node --test ui/test-in-place.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { broughtBefore, measureContext, neighboursOf, placeNotes, referenceOf, toLink, withNeighbours } from './src/inPlace.js';
import { applyFade } from './src/contextFade.js';
import { flatPartItems, partWorkItems } from './src/partWork.js';
import { pickOnPart } from './src/sketch/sketchLinkTool.js';
import { readSource } from './testSource.mjs';

const read = name => readSource(new URL(name, import.meta.url), 'utf8');
const place = { name: 'arm', file: 'User Library/Asm/Arm.mt', assembly: 'User Library/Asm/Main.mt', source: 'MT Main {}', meshes: [{ id: 'context:g.plate' }], pending: [], links: [] };
const SOURCE = 'MT Arm { parameters { parameter List<Point> plate_edge default [{coordinates:[1 mm, 0 mm, 0 mm]}]; } }';

test('only the part edited gets the other parts, and only its measurements read them', () => {
  assert.equal(withNeighbours({ meshes: [{ id: 'a' }] }, place, place.file).meshes.length, 2);
  const own = { meshes: [{ id: 'a' }] };
  assert.equal(withNeighbours(own, place, 'User Library/Asm/Main.mt'), own);
  assert.equal(withNeighbours(own, null, place.file), own);
  assert.equal(neighboursOf(place, 'x').length, 0);
  assert.deepEqual(measureContext(place.file, place), { context: { assembly: place.assembly, name: 'arm', source: 'MT Main {}' } });
  assert.deepEqual(measureContext('x', place), {});
});

test('the same edge is brought in once, and one undone in the part is not linked', () => {
  const picked = { take: 'edge', neighbour: 'plate.solid', points: [[1, 0, 0], [1, 2, 0]] }, with_ = { ...place, pending: [{ input: 'plate_edge', picked }, { input: 'gone', picked: { points: [[5, 5, 5]] } }] };
  assert.deepEqual(broughtBefore(with_, picked, SOURCE), { input: 'plate_edge', linked: true });
  assert.equal(broughtBefore(with_, { points: [[5, 5, 5]] }, SOURCE), null);
  assert.equal(broughtBefore(with_, { ...picked, neighbour: 'cover.solid' }, SOURCE), null);      // another part with an edge in the same place
  assert.deepEqual(toLink(with_, SOURCE).map(row => row.input), ['plate_edge']);
  assert.deepEqual(broughtBefore({ ...place, links: [{ input: 'plate_edge', reads: 'plate', points: picked.points }] }, picked, SOURCE), { input: 'plate_edge', linked: true });
  assert.deepEqual(['corner', 'edge', 'axis', 'face'].map(take => referenceOf(take, 'p')), ['inputs.p[0]', 'p_curve.curve', 'p_line.line', 'p_plane.plane']);
});

test('an edge the part has, whose link the assembly lost, is linked again instead of brought in twice', () => {
  const text = `MT Arm { parameters { parameter List<Point> plate_edge default [{coordinates:[100 mm, 0 mm, 1 in]}, {coordinates:[0.1 m, 6 cm, 25.4 mm]}]; }
    steps { module Geometry.Curves.EdgeThroughPoints plate_edge_curve; plate_edge_curve.points = inputs.plate_edge; } }`;
  const picked = { take: 'edge', neighbour: 'plate.solid', points: [[0.1, 0, 0.0254], [0.1, 0.06, 0.0254]] };
  assert.deepEqual(broughtBefore(place, picked, text), { input: 'plate_edge', linked: false });
  assert.equal(broughtBefore(place, { ...picked, take: 'axis' }, text), null);      // as an axis it needs a line of its own
  assert.equal(broughtBefore({ ...place, given: ['plate_edge'] }, picked, text), null);      // the assembly gives this input something else
  assert.equal(broughtBefore({ ...place, links: [{ input: 'plate_edge', reads: 'cover', points: picked.points }] }, picked, text), null);
});

test('where else the part is used, and what the assembly sets, is said', () => {
  const notes = placeNotes({ ...place, here: ['arm2'], elsewhere: ['User Library/Robot/Robot.mt'], given: ['long'], left_out: 1 });
  assert.match(notes[0], /here as arm2/); assert.match(notes[1], /Robot: it changes there too/); assert.match(notes[2], /sets long/); assert.match(notes[3], /1 body is not shown/);
  assert.deepEqual(placeNotes(place), []);
});

test('only the other parts are faded', () => {
  assert.deepEqual(withNeighbours({ meshes: [{ id: 'solid' }] }, place, place.file).meshes.map(mesh => Boolean(mesh.ghost)), [false, true]);
});

test('a faded part of Edit in context stays faded when the view gives it its look back', () => {
  const mesh = { userData: {}, material: { transparent: false, opacity: 1, depthWrite: true } }, meshes = new Map([['other', mesh]]);
  applyFade(meshes, []);
  mesh.material.opacity = 1;
  applyFade(meshes, []);
  assert.ok(mesh.material.opacity < 1);
  applyFade(meshes, null);
  assert.equal(mesh.material.opacity, 1);
});

test('Convert edge on another part asks the assembly', () => {
  const plane = { origin: [0, 0, 0], normal: [0, 0, 1] };
  const mesh = { id: 'context:g.plate', vertices: [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]],
    triangles: [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]] };
  const asked = pickOnPart({ meshes: [mesh], plane, source: '', sketch: 's', model: { items: [] }, faceBody: 'body.solid' }, { x: 50, y: 0, world: [0.5, 0] }, ([u, v]) => [u * 100, v * 100], 100);
  assert.equal(asked.neighbour, 'context:g.plate');
  assert.deepEqual(asked.near.at, [0.5, 0]);
});

test('Edit here is in the menus of a part and of a sub-assembly, not of a body drawn in the assembly', () => {
  for (const kind of ['part', 'assembly']) assert.ok(partWorkItems('arm', { kind }).some(row => row.id === 'edit-here'));
  assert.ok(!partWorkItems('arm', { kind: 'body' }).some(row => row.id === 'edit-here'));
  assert.ok(flatPartItems('arm', {}).some(row => row.id === 'edit-here'));
  assert.ok(partWorkItems('arm', { kind: 'assembly' }).flatMap(row => row.children || []).some(row => row.id === 'reach'));
  assert.match(read('./src/ThreeWireframe.jsx'), /startPartWork\(\{ mode: 'edit-here', name: part \}\)/);      // a double-click
});

test('a sub-assembly right-clicked in the 3D view can have a part inside moved or mated, as in the Browser', () => {
  assert.ok(['inside', 'reach'].every(id => flatPartItems('b', { kind: 'assembly' }).some(row => row.id === id)));
  assert.match(read('./src/ThreeWireframe.jsx'), /kind: subAssemblyParts\(.*'assembly' : 'part'/);
  assert.match(read('./src/PartWorkPanel.jsx'), /Only \{form\.part\} moves, as far as its own mates let it\. The parts it is mated to do not move/);
});
