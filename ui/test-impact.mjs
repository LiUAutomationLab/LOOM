// Simulation > Dynamics > Impact: the sums behind the panel (src/motion/impactModel.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { forcePlot, impactOverlay, impactVerdict, lasts, micro, newtons, placed, surface, unpack, verdictClass } from './src/motion/impactModel.js';

const pack = list => Buffer.from(list.buffer).toString('base64');
// one triangle, two pictures; the second bends its last corner by half the most
const film = unpack({
  count: 3, bent_m: 0.001, scale: 10, top_mpa: 100, floor_z: 0, whole_m: [[0, 0, 0], [0, 0, -0.5]], times_us: [0, 10],
  turn: [[1, 0, 0], [0, 1, 0], [0, 0, 1]], move: [0, 0, 1],
  faces: pack(Uint32Array.of(0, 1, 2)), rest: pack(Float32Array.of(0, 0, 1, 1, 0, 1, 0, 1, 1)),
  bent: pack(Int16Array.of(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 32767)),
  values: pack(Uint16Array.of(0, 0, 0, 0, 0, 65535)), most: pack(Uint16Array.of(0, 0, 65535)),
});

test('a picture moves the whole part and draws the bending larger', () => {
  const second = surface(film, 1);
  assert.deepEqual(second.positions.map(value => Number(value.toFixed(6))), [0, 0, 0.5, 1, 0, 0.5, 0, 1, 0.51]);
  assert.deepEqual(second.values, [0, 0, 100]);
});

test('at rest it shows the most each place reached', () => {
  const rest = surface(film);
  assert.deepEqual(rest.values, [0, 0, 100]);
  assert.deepEqual(rest.normals.slice(0, 3).map(Math.round), [0, 0, 1]);
});

test('the overlay has the floor, and the mark of the most stress only at rest', () => {
  const answer = { summary: { max_mpa: 80, at: [0, 1, 0] } };
  const still = impactOverlay(answer, film, null);
  assert.deepEqual(still.markers[0].at, [0, 1, 1]);
  assert.deepEqual(still.markers[0].at, placed(film, [0, 1, 0]));
  assert.ok(still.lines[0].points.every(point => point[2] === 0));
  assert.equal(impactOverlay(answer, film, 1).markers.length, 0);
  assert.equal(impactOverlay(answer, null, 1), null);
});

test('the force plot spans the run and touches the top', () => {
  const plot = forcePlot([[0, 0], [5, 200], [10, 0]], 116, 66);
  assert.equal(plot.points, '8.0,58.0 58.0,8.0 108.0,58.0');
  assert.equal(plot.top, 200);
  assert.equal(forcePlot([], 100, 50), null);
});

test('the verdict tells a yield stop from an answer', () => {
  const stopped = { yields: { label: 'Bracket', yield_mpa: 276, time_us: 61.8 } };
  assert.match(impactVerdict(stopped), /Bracket passes its yield strength of 276 MPa, 62 µs after/);
  assert.equal(verdictClass(stopped), 'bad');
  assert.equal(verdictClass({ safety_factor: 2 }), 'ok');
  assert.equal(verdictClass({ safety_factor: 1.2 }), 'close');
  assert.match(impactVerdict({ safety_factor: 2, max_mpa: 100 }), /safety factor 2\.00/);
});

test('numbers read well', () => {
  assert.equal(newtons(16800), '16.8 kN');
  assert.equal(newtons(1304.9), '1300 N');
  assert.equal(micro(61.8), '62 µs');
  assert.equal(micro(1500), '1.50 ms');
  assert.equal(lasts(0.5), 'about a minute');
  assert.equal(lasts(4.4), 'about 4 minutes');
});
