import assert from 'node:assert/strict';
import test from 'node:test';
import { boundsOf, boxGap, centreOffset, describeSelection, mm, sizeOf } from './src/selectionMeasure.js';

const near = (a, b) => Math.abs(a - b) < 1e-9;
const box = (min, max) => ({ min, max });

test('the box of some vertices, its size', () => {
  const b = boundsOf([[0, 0, 0], [0.06, 0.028, 0.03], [0.01, 0.02, 0.075]]);
  assert.deepEqual(b, { min: [0, 0, 0], max: [0.06, 0.028, 0.075] });
  assert.ok(sizeOf(b).every((v, i) => near(v, [0.06, 0.028, 0.075][i])));
  assert.equal(boundsOf([]), null);
  assert.equal(sizeOf(null), null);
});

test('the gap between two boxes is zero along an axis where they overlap', () => {
  const a = box([0, 0, 0], [0.01, 0.01, 0.01]);
  const apart = boxGap(a, box([0.03, 0, 0], [0.04, 0.01, 0.01]));            // 20 mm along x only
  assert.ok(near(apart.distance, 0.02) && !apart.overlap);
  assert.deepEqual(apart.parts.map(v => Number(v.toFixed(9))), [0.02, 0, 0]);
  const corner = boxGap(a, box([0.04, 0.05, 0], [0.05, 0.06, 0.01]));        // 30 mm in x, 40 mm in y: 50 mm
  assert.ok(near(corner.distance, 0.05));
  assert.ok(boxGap(a, box([0.005, 0.005, 0.005], [0.02, 0.02, 0.02])).overlap);
  assert.ok(near(boxGap(a, box([0.01, 0, 0], [0.02, 0.01, 0.01])).distance, 0));      // touching
  assert.equal(boxGap(a, null), null);
});

test('the centres of two boxes', () => {
  const c = centreOffset(box([0, 0, 0], [0.02, 0.02, 0.02]), box([0.04, 0, 0], [0.06, 0.02, 0.02]));
  assert.ok(near(c.distance, 0.04) && near(c.parts[0], 0.04) && near(c.parts[1], 0));
  assert.equal(centreOffset(null, null), null);
});

test('lengths in millimetres, short as they can be', () => {
  assert.equal(mm(0.012), '12 mm'); assert.equal(mm(0.0004), '0.4 mm'); assert.equal(mm(0.00125), '1.25 mm'); assert.equal(mm(0.0605), '60.5 mm'); assert.equal(mm(0), '0 mm');
});

test('the sentence for one, two and several bodies', () => {
  const a = { label: 'base', bounds: box([0, 0, 0], [0.06, 0.028, 0.03]) }, b = { label: 'wall', bounds: box([0.08, 0, 0], [0.1, 0.028, 0.075]) }, c = { label: 'hole', bounds: box([0, 0.1, 0], [0.01, 0.11, 0.01]) };
  assert.deepEqual(describeSelection([a]), { title: 'base', text: '60 mm × 28 mm × 30 mm' });
  const two = describeSelection([a, b]);
  assert.equal(two.title, 'base ↔ wall');
  assert.ok(two.text.startsWith('box gap 20 mm · centres'));   // the box figure, until the exact one is known (PF-056)
  assert.equal(describeSelection([a, { label: 'inside', bounds: box([0.01, 0.01, 0.01], [0.02, 0.02, 0.02]) }]).text.startsWith('the boxes overlap'), true);
  assert.deepEqual(describeSelection([a, b, c]), { title: '3 bodies', text: 'together 100 mm × 110 mm × 75 mm' });
  assert.equal(describeSelection([]), null);
  assert.equal(describeSelection([{ label: 'point' }]), null);                      // a selected point has no body
});
