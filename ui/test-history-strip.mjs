import assert from 'node:assert/strict';
import test from 'node:test';
import { barAfterChip, featureAtPointer, markerFor } from './src/historyStrip.js';

const chips = ['sketch1', 'extrude1', 'plane1', 'sketch2', 'cut1'].map(name => ({ name }));
const features = ['sketch1', 'extrude1', 'sketch2', 'cut1'].map(name => ({ name }));   // plane1 builds nothing: not a replay step

test('the bar sits after the chip of its feature, at the end when the whole model shows', () => {
  assert.equal(barAfterChip(chips, features, 2), 1);   // after extrude1
  assert.equal(barAfterChip(chips, features, 3), 3);   // after sketch2 (plane1 is skipped by numbering)
  assert.equal(barAfterChip(chips, features, 4), 4);
  assert.equal(barAfterChip(chips, [], 0), 4);
  assert.equal(barAfterChip([], features, 1), -1);
});

test('a drag lands after the last feature chip left of the pointer', () => {
  const rects = chips.map((chip, i) => ({ name: chip.name, left: i * 100, width: 80 }));
  assert.equal(featureAtPointer(rects, features, 10), 1, 'never before the first feature');
  assert.equal(featureAtPointer(rects, features, 145), 2, 'past the middle of extrude1');
  assert.equal(featureAtPointer(rects, features, 260), 2, 'plane1 is not a step');
  assert.equal(featureAtPointer(rects, features, 999), 4);
});

test('moving the bar rolls the History marker; the end clears it', () => {
  assert.equal(markerFor(features, 2), 'extrude1');
  assert.equal(markerFor(features, 4), null);
  assert.equal(markerFor(features, 9), null);
  assert.equal(markerFor(features, 0), 'sketch1');
});

test('a sketch pairs with the feature right after it that reads it, and only then', async () => {
  const { sketchPairs } = await import('./src/historyStrip.js');
  const modules = [{ name: 'sketch1', class: 'Geometry.Sketches.Sketch' }, { name: 'extrude1', class: 'Geometry.Solids.Extrude' },
    { name: 'sketch2', class: 'Geometry.Sketches.Sketch' }, { name: 'fillet1', class: 'Geometry.Solids.Fillet' }, { name: 'cut1', class: 'Geometry.Solids.Cut' },
    { name: 'sketch3', class: 'Geometry.Sketches.Sketch' }, { name: 'a', class: 'Geometry.Solids.Extrude' }, { name: 'b', class: 'Geometry.Solids.Extrude' }];
  const source = `extrude1.profile = sketch1.profile;
    fillet1.body = extrude1.solid;
    cut1.profile = sketch2.profile;
    a.profile = sketch3.profile;
    b.profile = sketch3.profile;`;
  assert.deepEqual([...sketchPairs(modules, source)], [['sketch1', 'extrude1']]);   // sketch2's reader is not next; sketch3 has two readers
});
