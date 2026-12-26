// Marks on the 3D view for the Chat (Chat agent plan, step 2) and the record of what the person looks at (step 1): the pure parts.
import assert from 'node:assert/strict';
import test from 'node:test';
import { bodiesUnder, placesOn, samplesOf, shapeOf } from './src/markShapes.js';
import { markForSend, markLabel, markTitle, viewRecord } from './src/chat/viewRecord.js';

const ring = (r, turn = 1, n = 40) => Array.from({ length: n + 1 }, (_, i) => [100 + r * Math.cos(2 * Math.PI * turn * i / n), 100 + r * Math.sin(2 * Math.PI * turn * i / n)]);

test('a stroke is a spot, a circle, a line or an arrow', () => {
  assert.equal(shapeOf([[5, 5]]), 'spot');
  assert.equal(shapeOf([[5, 5], [8, 7]]), 'spot');
  assert.equal(shapeOf(ring(30)), 'circle');
  assert.equal(shapeOf(ring(30, 0.93)), 'circle');            // not quite closed
  assert.equal(shapeOf(ring(30, 0.5)), 'line');               // half a ring
  assert.equal(shapeOf([[0, 0], [50, 3], [90, 0]]), 'line');
  assert.equal(shapeOf([[0, 0], [90, 2], [1, 3]]), 'line');   // there and back is no circle
  assert.equal(shapeOf([[0, 0], [90, 0]], { arrow: true }), 'arrow');
  assert.equal(shapeOf([[0, 0], [2, 0]], { arrow: true }), 'spot');
});

test('the samples: a circle by its rim and inside, an arrow by its tip', () => {
  const circle = samplesOf(ring(30));
  assert.equal(circle.rim.length, 16);
  assert.ok(circle.rim.every(p => Math.abs(Math.hypot(p[0] - 100, p[1] - 100) - 30) < 0.5));
  assert.ok(Math.hypot(circle.centre[0] - 100, circle.centre[1] - 100) < 0.5);
  assert.deepEqual(samplesOf([[0, 0], [90, 0]], { arrow: true }).centre, [90, 0]);
  assert.deepEqual(samplesOf([[0, 0], [80, 0]]).centre, [40, 0]);
});

test('several parts under a mark are all offered, the most covered first, a sliver not', () => {
  const hits = [...Array(40).fill({ body: 'leg' }), ...Array(7).fill({ body: 'cup' }), { body: 'far' }, null];
  assert.deepEqual(bodiesUnder(hits).map(row => row.body), ['leg', 'cup']);
});

test('a circle round a hole has its middle on the nearest place of the body', () => {
  const screen = { centre: [0, 0], inside: [[0, 0], [5, 0], [9, 0]] }, at = x => ({ body: 'a', point: [x, 0, 0], direction: [0, 0, 1] });
  assert.deepEqual(placesOn('a', { centre: null, inside: [null, at(5), at(9)], rim: [at(10), { body: 'b', point: [0, 0, 0] }, null], screen }),
    { centre: [5, 0, 0], direction: [0, 0, 1], rim: [[10, 0, 0]] });
  assert.equal(placesOn('c', { centre: null, inside: [null, at(5), at(9)], rim: [], screen }), null);
});

test('the record says only what is set, and a mark holds the job only to a named part', () => {
  assert.deepEqual(viewRecord({}), { workspace: 'design' });
  assert.deepEqual(viewRecord({ state: { hidden: ['geometry_mt_outputs.legs[0]', 'geometry_mt_outputs.legs[0]'], section: ['x = 0 mm'], camera: null }, tab: 'model' }), { workspace: 'design', tab: 'model', hidden: ['legs[0]'], section: ['x = 0 mm'] });
  const record = { part: 'top', face: 'top.top', about: 'flat, 82 x 240 mm', centre_mm: [1, 2, 3], across_mm: 25, edges: [{ name: 'front edge', mm: 40 }] };
  assert.equal(markForSend({ shape: 'circle', record, only: true, body: 'b' }).only, true);
  assert.equal(markForSend({ shape: 'circle', record: { ...record, part: '' }, only: true, body: 'b' }).only, false);
  assert.equal(markLabel({ shape: 'circle', record }), 'Circle · top.top');
  assert.equal(markTitle({ record }), 'flat, 82 x 240 mm · at 1, 2, 3 mm · 25 mm across · front edge 40 mm away');
});
