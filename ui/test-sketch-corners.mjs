import assert from 'node:assert/strict';
import test from 'node:test';
import { arcPath, cornerArc, cornerPoints, filletCorners, lastValue, rememberValue, sharedCorner } from './src/sketch/sketchCorners.js';

const near = (a, b) => Math.abs(a - b) < 1e-9;

test('the arc of a right-angle corner starts one radius from the corner, with its centre one radius in from both lines', () => {
  const arc = cornerArc([0, 0], [100, 0], [0, 100], 10);
  assert.ok(near(arc.reach, 10));
  assert.ok(arc.t1.every((v, i) => near(v, [10, 0][i])) && arc.t2.every((v, i) => near(v, [0, 10][i])));
  assert.ok(arc.centre.every((v, i) => near(v, [10, 10][i])));
});

test('a sharper corner starts the arc further out, and a radius that does not fit gives nothing', () => {
  const sharp = cornerArc([0, 0], [100, 0], [100, 50], 5);                          // about 26.6 degrees: tan(half) is small, so the reach is long
  assert.ok(sharp.reach > 5 * 3);
  assert.ok(near(Math.hypot(sharp.centre[0] - sharp.t1[0], sharp.centre[1] - sharp.t1[1]), 5));    // the centre is one radius from the tangent point
  assert.equal(cornerArc([0, 0], [20, 0], [0, 100], 30), null);                      // too short for it
  assert.equal(cornerArc([0, 0], [100, 0], [-100, 0], 5), null);                     // along each other: no corner
  assert.equal(cornerArc([0, 0], [100, 0], [0, 100], 0), null);
});

test('the arc path runs the short way round', () => {
  const arc = cornerArc([0, 0], [100, 0], [0, 100], 10);
  const path = arcPath(arc.t1, arc.t2, arc.centre, 10);
  assert.ok(path.startsWith('M10 0A10 10 0 0 '));
  assert.ok(path.endsWith(' 0 10'));
});

const edges = [{ name: 'l1', t: 'line', a: 'p1', b: 'p2' }, { name: 'l2', t: 'line', a: 'p2', b: 'p3' }, { name: 'l3', t: 'line', a: 'p3', b: 'p4' }, { name: 'chord', t: 'line', a: 'p1', b: 'p2' }];

test('a corner is picked by its two lines', () => {
  assert.equal(sharedCorner(edges, 'l1', 'l2'), 'p2');
  assert.equal(sharedCorner(edges, 'l1', 'l3'), null);                                // they do not meet
  assert.equal(sharedCorner(edges, 'l1', 'l1'), null);
  assert.equal(sharedCorner(edges, 'l1', 'chord'), null);                             // they share both ends: not one corner
  assert.equal(sharedCorner(edges, 'l1', 'nothing'), null);
});

// a unit square of four lines, in the model shape the editor keeps
const square = () => {
  const points = [['p1', 0, 0], ['p2', 0.1, 0], ['p3', 0.1, 0.1], ['p4', 0, 0.1]];
  const items = [...points.map(([name, u, v]) => ({ t: 'point', name, u, v })), { t: 'line', name: 'l1', a: 'p1', b: 'p2' }, { t: 'line', name: 'l2', a: 'p2', b: 'p3' }, { t: 'line', name: 'l3', a: 'p3', b: 'p4' }, { t: 'line', name: 'l4', a: 'p4', b: 'p1' }];
  return { items, dims: [], angles: [] };
};

test('corner points are the points where exactly two lines end', () => {
  const model = square();
  assert.deepEqual(cornerPoints(model, ['p1', 'p2', 'nope']), ['p1', 'p2']);
});

test('several corners round with one radius that they share', () => {
  const model = square();
  const { model: next, done, failed } = filletCorners(model, ['p1', 'p2', 'p3'], 0.01, '8 mm');
  assert.deepEqual(done, ['p1', 'p2', 'p3']); assert.deepEqual(failed, []);
  const fillets = next.items.filter(item => item.t === 'fillet');
  assert.equal(fillets.length, 3);
  assert.deepEqual([...new Set(fillets.map(item => item.value))], ['#0']);          // one dimension for all of them
  assert.deepEqual(next.dims, ['8 mm']);
  const tooBig = filletCorners(model, ['p1', 'p2'], 0.2, '200 mm');                  // does not fit the 100 mm sides
  assert.deepEqual([tooBig.done, tooBig.failed], [[], ['p1', 'p2']]);
  assert.equal(tooBig.model.dims.length, 0);
  const one = filletCorners(model, ['p1', 'p2'], 0.01, '8 mm'), again = filletCorners(one.model, ['p1', 'p3'], 0.01, '8 mm');   // p1 is rounded already
  assert.deepEqual([again.done, again.failed], [['p3'], ['p1']]);
});

test('the last value is kept and offered again', () => {
  const data = {}; const store = { getItem: key => data[key] ?? null, setItem: (key, value) => { data[key] = value; } };
  assert.equal(lastValue(store, 'k', '5 mm'), '5 mm');
  rememberValue(store, 'k', ' 8 mm '); assert.equal(lastValue(store, 'k', '5 mm'), '8 mm');
  rememberValue(store, 'k', '   '); assert.equal(lastValue(store, 'k', '5 mm'), '8 mm');
  assert.equal(lastValue(undefined, 'k', '5 mm'), '5 mm');
  assert.equal(lastValue({ getItem: () => { throw new Error('off'); } }, 'k', '2 mm'), '2 mm');
});
