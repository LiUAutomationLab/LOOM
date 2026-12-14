import assert from 'node:assert/strict';
import { faceBoundarySegments, silhouettePath } from './src/sketch/sketchUnderlay.js';
import { addConverted, isConstruction, setConstruction } from './src/sketch/sketchModel.js';

// a 10 x 6 x 2 box (metres x1000 simplified): top face z=2 as two triangles
const V = [[0,0,0],[10,0,0],[10,6,0],[0,6,0],[0,0,2],[10,0,2],[10,6,2],[0,6,2]];
const T = [[4,5,6],[4,6,7],[0,2,1],[0,3,2],[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]];
const mesh = { id: 'box', vertices: V, triangles: T };
const plane = { origin: [0, 0, 2], normal: [0, 0, 1] };
const segments = faceBoundarySegments([mesh], plane);
assert.equal(segments.length, 4, 'a rectangular face has four boundary lines');
assert.ok(silhouettePath([mesh], plane).length > 0, 'the box has a silhouette seen from above');
const model = addConverted({ items: [], dims: [] }, segments);
assert.equal(model.items.filter(i => i.t === 'line').length, 4);
assert.equal(model.items.filter(i => i.t === 'point').length, 4, 'corners are shared');
assert.ok(model.items.filter(i => i.t === 'point').every(p => p.fixed));
assert.ok(model.items.filter(i => i.t === 'line').every(l => isConstruction(model, l.name)), 'face edges come in as construction (item 14)');
console.log('ok');

{
  const ring = Array.from({ length: 24 }, (_, i) => [[Math.cos(i / 24 * 2 * Math.PI) * 3 + 1, Math.sin(i / 24 * 2 * Math.PI) * 3], [Math.cos((i + 1) / 24 * 2 * Math.PI) * 3 + 1, Math.sin((i + 1) / 24 * 2 * Math.PI) * 3]]);
  const m = addConverted({ items: [], dims: [] }, [...segments, ...ring]);
  assert.equal(m.items.filter(i => i.t === 'circle').length, 1, 'a faceted ring is one circle');
  assert.equal(m.items.filter(i => i.t === 'line').length, 4, 'the rectangle stays four lines');
  assert.ok(Math.abs(m.items.find(i => i.t === 'circle').r - 3) < 0.05);
  const circle = m.items.find(i => i.t === 'circle');
  assert.ok(m.items.some(i => i.t === 'point' && i.name === circle.c), 'the circle centre is a point of the sketch');
  assert.ok(isConstruction(m, circle.name), 'the circle is construction too');
  const used = setConstruction(m, circle.name, false);
  assert.ok(!isConstruction(used, circle.name) && isConstruction(used, m.items.find(i => i.t === 'line').name), 'unticking one keeps the others');
}
console.log('ok too');
