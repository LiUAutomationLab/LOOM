import assert from 'node:assert/strict';
import test from 'node:test';
import { atOfAnchor, placedTarget, readSketch, writeItem } from './src/sketch/sketchModel.js';

const sketch = readSketch(['point a 0mm 0mm', 'point b 40mm 0mm', 'point c 40mm 20mm', 'line l1 a b', 'circle c1 c 5mm'], ['40 mm']);

test('a dimension written with "at" reads back with where its value goes, and writes the same', () => {
  const model = readSketch(['dim dx a b #0 at 0mm -12mm', 'ref dy b c at 8mm 0mm', 'dim diameter c1 #1 at 6mm 6mm'], ['40 mm', '10 mm']);
  const [dx, dy, dia] = model.items;
  assert.deepEqual(dx.at.map(v => Math.round(v * 1e6)), [0, -12000]);
  assert.equal(dy.driven, true);
  assert.deepEqual(dy.at.map(v => Math.round(v * 1e6)), [8000, 0]);
  assert.equal(writeItem(dx), 'dim dx a b #0 at 0mm -12mm');
  assert.equal(writeItem(dy), 'ref dy b c at 8mm 0mm');
  assert.equal(writeItem(dia), 'dim diameter c1 #1 at 6mm 6mm');
  assert.equal(writeItem(readSketch(['dim dx a b #0']).items[0]), 'dim dx a b #0', 'without at nothing changes');
});

test('a bad "at" is kept as typed, not read as a dimension', () => {
  const [item] = readSketch(['dim dx a b #0 at here 3mm']).items;
  assert.equal(item.t, 'raw');
});

test('placing a line pick: below or above gives the horizontal length, beside it the vertical; at is from the middle', () => {
  const below = placedTarget(sketch, { a: 'a', b: 'c' }, [0.02, -0.01]);
  assert.equal(below.kind, 'dx');
  assert.deepEqual(below.at.map(v => Math.round(v * 1e6)), [0, -20000]);       // the middle is (20, 10) mm
  assert.equal(placedTarget(sketch, { a: 'a', b: 'c' }, [-0.01, 0.01]).kind, 'dy');
  assert.equal(placedTarget(sketch, { a: 'a', b: 'b', kind: 'dx' }, [0.02, 0.03]).kind, 'dx', 'a chosen kind is kept');
});

test('placing a circle: at is from its centre; a missing point gives nothing', () => {
  const placed = placedTarget(sketch, { edge: 'c1' }, [0.05, 0.03]);
  assert.deepEqual(placed.at.map(v => Math.round(v * 1e6)), [10000, 10000]);
  assert.equal(placedTarget(sketch, { a: 'a', b: 'gone' }, [0, 0]), null);
});

test('where a value is drawn now turns back into its at', () => {
  const toWorld = (x, y) => [x / 1000, -y / 1000];       // 1 px = 1 mm, y down
  assert.deepEqual(atOfAnchor(sketch, { kind: 'dx', a: 'a', b: 'b' }, [20, 12], toWorld).map(v => Math.round(v * 1e6)), [0, -12000]);
  assert.deepEqual(atOfAnchor(sketch, { kind: 'radius', edge: 'c1' }, [50, -20], toWorld).map(v => Math.round(v * 1e6)), [10000, 0]);
});

test('Fit frames the placed values too: where each one stands on the plane', async () => {
  const { placedLabelSpots } = await import('./src/sketch/sketchModel.js');
  const model = readSketch(['point a 0mm 0mm', 'point b 40mm 0mm', 'point c 40mm 20mm', 'circle c1 c 5mm', 'dim dx a b #0 at 0mm -30mm', 'dim diameter c1 #1 at 20mm 20mm', 'dim dy b c #2'], ['40 mm', '10 mm', '20 mm']);
  assert.deepEqual(placedLabelSpots(model).map(([u, v]) => [Math.round(u * 1e6), Math.round(v * 1e6)]), [[20000, -30000], [60000, 40000]]);     // the unplaced dy adds nothing
});
