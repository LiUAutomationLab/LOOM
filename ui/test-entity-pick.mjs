import assert from 'node:assert/strict';
import test from 'node:test';
import { faceFacts, faceTopology, tangentFaces, faceOutline, loopSegments, edgeFacts, pairMeasure, describeEntities, segmentDistance, entityCursor, pickOptions, acuteAngle } from './src/entityPick.js';

const near = (a, b, e = 1e-9) => Math.abs(a - b) < e;
// a 10 x 20 x 30 mm box as 6 faces of 2 triangles: -x, +x, -y, +y, -z, +z (outward winding is not needed here)
function box(x = 0.01, y = 0.02, z = 0.03) {
  const v = [[0,0,0],[x,0,0],[x,y,0],[0,y,0],[0,0,z],[x,0,z],[x,y,z],[0,y,z]];
  const quads = [[0,4,7,3],[1,2,6,5],[0,1,5,4],[3,7,6,2],[0,3,2,1],[4,5,6,7]];
  const positions = [], index = [];
  for (const q of quads) { const base = positions.length / 3; q.forEach(i => positions.push(...v[i])); index.push(base, base + 1, base + 2, base, base + 2, base + 3); }
  return { positions, index, faceEnds: [2, 4, 6, 8, 10, 12] };
}

test('a flat face: area, normal, middle', () => {
  const b = box(), f = faceFacts(b.positions, b.index, [10, 12]);   // +z, 10 x 20 mm
  assert.ok(near(f.area, 0.01 * 0.02) && f.planar);
  assert.ok(near(Math.abs(f.normal[2]), 1));
  assert.ok(near(f.centroid[0], 0.005) && near(f.centroid[1], 0.01) && near(f.centroid[2], 0.03));
});

test('faces of a box are not tangent; a flat strip cut in two is', () => {
  const b = box(), t = faceTopology(b.positions, b.index, b.faceEnds);
  assert.deepEqual(tangentFaces(t, 0), [0]);
  const positions = [0,0,0, 1,0,0, 1,1,0, 0,1,0, 1,0,0, 2,0,0, 2,1,0, 1,1,0], index = [0,1,2,0,2,3, 4,5,6,4,6,7];
  const strip = faceTopology(positions, index, [2, 4]);
  assert.deepEqual(tangentFaces(strip, 0).sort(), [0, 1]);
  assert.equal(faceOutline(t, 5).length, 4);
});

test('the outline of a face picks out its edge segments', () => {
  const b = box(), t = faceTopology(b.positions, b.index, b.faceEnds), outline = faceOutline(t, 5);
  const corners = [[0,0,0],[.01,0,0],[.01,.02,0],[0,.02,0],[0,0,.03],[.01,0,.03],[.01,.02,.03],[0,.02,.03]];
  const pairs = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]], pos = pairs.flatMap(([i, j]) => [...corners[i], ...corners[j]]);
  assert.deepEqual(loopSegments(pos, outline), [4, 5, 6, 7]);
});

test('edges: a straight one, a circle, an arc, a polyline', () => {
  const line = edgeFacts([0,0,0, 0.02,0,0], [0]);
  assert.equal(line.shape, 'line'); assert.ok(near(line.length, 0.02));
  const n = 48, r = 0.005, circle = [];
  for (let i = 0; i < n; i++) { const a = i / n * 2 * Math.PI, c = (i + 1) / n * 2 * Math.PI; circle.push(r * Math.cos(a), r * Math.sin(a), 0.01, r * Math.cos(c), r * Math.sin(c), 0.01); }
  const e = edgeFacts(circle, [...Array(n).keys()]);
  assert.equal(e.shape, 'circle'); assert.ok(e.closed); assert.ok(near(e.radius, r, 1e-7)); assert.ok(near(e.centre[2], 0.01));
  const arc = edgeFacts(circle, [...Array(12).keys()]);
  assert.equal(arc.shape, 'circle'); assert.ok(!arc.closed); assert.ok(near(arc.radius, r, 1e-7));
  const bent = edgeFacts([0,0,0, 1,0,0, 1,0,0, 1,1,0], [0, 1]);
  assert.equal(bent.shape, 'curve'); assert.ok(near(bent.length, 2));
});

test('two faces: parallel gap, angle between planes', () => {
  const b = box(), a = { kind: 'face', facts: faceFacts(b.positions, b.index, [0, 2]) }, c = { kind: 'face', facts: faceFacts(b.positions, b.index, [2, 4]) };
  assert.match(pairMeasure(a, c).text, /^parallel, 10 mm apart/);
  const d = { kind: 'face', facts: faceFacts(b.positions, b.index, [10, 12]) };
  assert.match(pairMeasure(a, d).text, /^90°/);
});

test('an edge and a face, two edges, two corners', () => {
  const b = box(), top = { kind: 'face', facts: faceFacts(b.positions, b.index, [10, 12]) };
  const parallel = { kind: 'edge', facts: edgeFacts([0,0,0.01, 0.02,0,0.01], [0]) };
  assert.match(pairMeasure(parallel, top).text, /parallel to the face, 20 mm/);
  const standing = { kind: 'edge', facts: edgeFacts([0,0,0, 0,0,0.03], [0]) };
  assert.match(pairMeasure(standing, top).text, /^90° to the face/);
  const e2 = { kind: 'edge', facts: edgeFacts([0.01,0,0, 0.01,0,0.03], [0]) };
  assert.match(pairMeasure(standing, e2).text, /^parallel, 10 mm apart/);
  assert.match(pairMeasure({ kind: 'vertex', facts: { point: [0, 0, 0] } }, { kind: 'vertex', facts: { point: [0.03, 0.04, 0] } }).text, /^50 mm apart/);
  assert.ok(near(segmentDistance([0,0,0], [1,0,0], [0.5,1,1], [0.5,1,-1]), 1));
  assert.ok(near(acuteAngle([1,0,0], [-1,1,0]), 45));
});

test('describing one, two and many', () => {
  const b = box(), face = { kind: 'face', facts: faceFacts(b.positions, b.index, [10, 12]) };
  assert.match(describeEntities([face]).text, /^200 mm²/);
  const edge = { kind: 'edge', facts: edgeFacts([0,0,0, 0.02,0,0], [0]) };
  assert.equal(describeEntities([edge]).text, 'straight, 20 mm long');
  assert.equal(describeEntities([edge, face]).title, 'Edge ↔ Flat face');
  assert.equal(describeEntities([edge, edge, face]).title, '1 faces, 2 edges');
  assert.equal(describeEntities([]), null);
});

test('pointer per entity and the pick options per mode', () => {
  for (const kind of ['face', 'edge', 'vertex']) assert.match(entityCursor(kind), /^url\("data:image\/svg\+xml/);
  assert.notEqual(entityCursor('face'), entityCursor('edge'));
  assert.equal(entityCursor('body'), 'pointer');
  assert.deepEqual(pickOptions('face'), { only: 'face', snap: null });
  assert.deepEqual(pickOptions('all'), { only: null, snap: 'vertex' });
});

test('corner mode, mode keys and the F5 / F7 steps', async () => {
  const { ENTITY_MODES, nextMode, toggleFilters, MODE_KEYS, modeTitle } = await import('./src/entityPick.js');
  assert.deepEqual(pickOptions('vertex'), { only: 'vertex', snap: 'vertex' });
  assert.ok(ENTITY_MODES.some(([id]) => id === 'vertex'));
  for (const [id] of ENTITY_MODES) assert.match(MODE_KEYS[id], /^Shift\+[A-Z]$/);
  assert.equal(new Set(Object.values(MODE_KEYS)).size, ENTITY_MODES.length);
  assert.equal(modeTitle('edge', 'Click picks an edge'), 'Click picks an edge (Shift+E)');
  const seen = []; let m = 'body'; for (let i = 0; i < ENTITY_MODES.length; i++) { m = nextMode(m); seen.push(m); }
  assert.deepEqual(seen, ['face', 'edge', 'vertex', 'all', 'body']);
  assert.deepEqual(toggleFilters('edge', null), { mode: 'body', last: 'edge' });
  assert.deepEqual(toggleFilters('body', 'edge'), { mode: 'edge', last: 'edge' });
  assert.deepEqual(toggleFilters('body', null), { mode: 'face', last: null });
});

// Audit PF-008 (2026-12-08): Select Loop from an edge picks the edges round a face the edge bounds.
test('Select Loop from an edge: the loop round a face it bounds', async () => {
  const { edgeLoop } = await import('./src/entityPick.js');
  const b = box(), t = faceTopology(b.positions, b.index, b.faceEnds);
  const corners = [[0,0,0],[.01,0,0],[.01,.02,0],[0,.02,0],[0,0,.03],[.01,0,.03],[.01,.02,.03],[0,.02,.03]];
  const pairs = [[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,7],[7,4],[0,4],[1,5],[2,6],[3,7]], pos = pairs.flatMap(([i, j]) => [...corners[i], ...corners[j]]);
  for (const seed of [4, 5, 6, 7]) assert.ok(edgeLoop(t, pos, seed).includes(seed));
  assert.equal(edgeLoop(t, pos, 4).length, 4);                     // a top edge: the four edges of a face it bounds
  assert.deepEqual(edgeLoop(t, pos, 8).length, 4);                 // an upright edge: the loop of one of its two side faces
  assert.deepEqual(edgeLoop(t, [...pos, 1, 1, 1, 2, 2, 2], 12), []);   // a segment on no face
  assert.deepEqual(edgeLoop(t, pos, 99), []);
});

// Audit PF-016 (2026-12-08): a new user starts in the All pick mode (a click takes the face, edge or corner under the pointer); a stored mode still wins, and an
// open feature panel still takes bodies from a click in every mode.
test('All is the start pick mode; a stored choice is kept; a feature panel still takes body clicks', async () => {
  const { readFileSync } = await import('node:fs');
  const tools = readFileSync(new URL('./src/EntityTools.jsx', import.meta.url), 'utf8');
  assert.match(tools, /export const DEFAULT_ENTITY_MODE = 'all';/);
  assert.match(tools, /return ENTITY_MODES\.some\(\(\[id\]\) => id === mode\) \? mode : DEFAULT_ENTITY_MODE; \} catch \{ return DEFAULT_ENTITY_MODE; \}/);
  const { ENTITY_MODES } = await import('./src/entityPick.js');
  assert.ok(ENTITY_MODES.some(([id]) => id === 'all'));
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /const bodyClick = entityMode === 'body' \|\| featurePanelOpen\(\);/);
  assert.match(view, /if \(!bodyClick && entityClick\(event\)\)/);
});
