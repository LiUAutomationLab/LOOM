import assert from 'node:assert/strict';
import test from 'node:test';
import { promptSpot } from './src/sketch/sketchInput.js';
import { profileEdges, readSketch } from './src/sketch/sketchModel.js';

const view = { w: 800, h: 600 }, box = { w: 230, h: 180 };
const overlap = ([left, top], a) => Math.max(0, Math.min(left + box.w, a.x1) - Math.max(left, a.x0)) * Math.max(0, Math.min(top + box.h, a.y1) - Math.max(top, a.y0));

test('the value box opens below-right of the click when that is clear', () => {
  assert.deepEqual(promptSpot([300, 200], view, { x0: 100, y0: 100, x1: 200, y1: 150 }, box), [310, 210]);
  assert.deepEqual(promptSpot([300, 200], view, null, box), [310, 210]);
});

test('it opens beside the picked shape, not over it (the hole whose diameter it asks for)', () => {
  const hole = { x0: 300, y0: 210, x1: 360, y1: 270 }, spot = promptSpot([330, 200], view, hole, box);
  assert.equal(overlap(spot, hole), 0);
});

test('it stays inside the view, and never over the place just clicked', () => {
  const [left, top] = promptSpot([780, 590], view, null, box);
  assert.ok(left + box.w <= view.w - 8 && top + box.h <= view.h - 8);
  assert.ok(!(780 >= left && 780 <= left + box.w && 590 >= top && 590 <= top + box.h));
});

test('only profile edges make an open profile: a centre line or construction alone does not', () => {
  assert.equal(profileEdges(readSketch(['point p1 0mm 70mm', 'axis ax1 O p1'])).length, 0);
  assert.equal(profileEdges(readSketch(['point p1 0mm 70mm', 'line l1 O p1', 'construction l1'])).length, 0);
  assert.equal(profileEdges(readSketch(['point p1 0mm 70mm', 'line l1 O p1'])).length, 1);
});

test('Revolve takes the centre line of the sketch its profile came from (pass 4)', async () => {
  const { sketchAxisFor } = await import('./src/preselect.js');
  const inputs = [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'axis', type: 'Line' }];
  const suggestions = [{ text: 'sketch1.profile', type: 'ClosedProfile' }, { text: 'sketch1.axis', type: 'Line' }, { text: 'sketch2.axis', type: 'Line' }];
  assert.equal(sketchAxisFor(inputs, { profile: 'sketch1.profile' }, suggestions).axis, 'sketch1.axis');
  assert.equal(sketchAxisFor(inputs, { profile: 'sketch1.profile', axis: 'line9' }, suggestions).axis, 'line9', 'a chosen axis is kept');
  assert.equal(sketchAxisFor(inputs, { profile: 'other.profile' }, suggestions).axis, undefined);
});

test('other sketches show on this sketch plane: projected along its normal, the one being edited left out (pass 5)', async () => {
  const { otherSketchLines } = await import('./src/sketch/sketchUnderlay.js');
  const overlay = { sketches: [{ name: 'sketch1', lines: [[[0.03, 0.02, 0], [-0.03, 0.02, 0]]], construction: [] }, { name: 'sketch2', lines: [[[0, 0, 0.05], [0.01, 0, 0.05]]] }] };
  const lines = otherSketchLines(overlay, { origin: [0, 0, 0.05], normal: [0, 0, 1] }, 'sketch2');
  assert.equal(lines.length, 1);
  assert.deepEqual(lines[0].map(p => p.map(c => Math.round(c * 1e6))), [[30000, 20000], [-30000, 20000]]);
  assert.deepEqual(otherSketchLines(null, { normal: [0, 0, 1] }), []);
});

test('with the shapes all round the click (a pattern\'s copies round its centre), the box goes beyond them (pass 6)', () => {
  const ring = { x0: 200, y0: 150, x1: 420, y1: 370 }, spot = promptSpot([310, 260], view, ring, box);
  assert.equal(overlap(spot, ring), 0);
  assert.ok(spot[0] >= 8 && spot[1] >= 8 && spot[0] + box.w <= view.w - 8 && spot[1] + box.h <= view.h - 8, 'inside the view');
});
