import test from 'node:test';
import assert from 'node:assert/strict';
import { addPick, countPicks, dropLastPick, pickOnlyFor } from './src/moduleCommands.js';

test('picks are counted and taken back one at a time', () => {
  let text = addPick('', 'List<Point>', [0.05, 0, 0]);
  text = addPick(text, 'List<Point>', [0.05, 0.05, 0.03]);
  assert.equal(countPicks(text), 2);
  text = dropLastPick(text);
  assert.equal(countPicks(text), 1);
  assert.ok(text.startsWith('[Pick(') && text.endsWith(')]'));
  assert.equal(dropLastPick(text), '');
  assert.equal(countPicks(''), 0);
});

test('edges to leave out are picked like edges to treat, for the edge classes only', () => {
  assert.equal(pickOnlyFor('Geometry.Operations.FilletEdges', 'except'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.ChamferEdges', 'at'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.PressPullFaces', 'except'), null);
  assert.equal(pickOnlyFor('Geometry.Operations.FilletEdges', 'radius'), null);
});

test('the size handle sits at the last edge clicked', async () => {
  const { lastPick, valueHandleFor } = await import('./src/moduleCommands.js');
  assert.deepEqual(lastPick('[Pick(0.05, 0.0, 0.0, 0, 0, 1), Pick(0.1, 0.02, 0.03, 0, 0, 1)]'), [0.1, 0.02, 0.03]);
  assert.equal(lastPick(''), null);
  assert.equal(valueHandleFor('Geometry.Operations.FilletEdges').field, 'radius');
  assert.equal(valueHandleFor('Geometry.Operations.ShellSolid').anchor, 'model');
  assert.equal(valueHandleFor('Geometry.Solids.Box'), null);
});

test('a plain point field snaps to corners; at fields and face or edge fields do not', async () => {
  const { pickSnapFor } = await import('./src/moduleCommands.js');
  assert.equal(pickSnapFor('Geometry.Solids.Box', 'corner'), 'vertex');
  assert.equal(pickSnapFor('Geometry.Hardware.HoleWizard', 'at'), 'centre');   // pass 12: a hole snaps to the centre of the face outline
  assert.equal(pickSnapFor('Geometry.Operations.FilletEdges', 'except'), null);
});

test('a feature panel open or just closed counts as a command under way (the ribbon then keeps its workspace)', async () => {
  const { featureCommandRecent, setFeaturePanelOpen } = await import('./src/featurePicking.js');
  setFeaturePanelOpen(true);
  assert.equal(featureCommandRecent(), true);
  setFeaturePanelOpen(false);
  assert.equal(featureCommandRecent(), true);
  assert.equal(featureCommandRecent(Date.now() + 10000), false);
});

// picks as the file stores them (with a unit) read back the same as the plain metres a click sends
import { lastPick as lastPickWithUnits, parseDirectedPicks as parseWithUnits } from './src/moduleCommands.js';
{
  const close = (a, b) => a.every((value, i) => Math.abs(value - b[i]) < 1e-9);
  assert.ok(close(lastPickWithUnits('[Pick(0.02, 0.01, 0.006)]'), [0.02, 0.01, 0.006]));
  assert.ok(close(lastPickWithUnits('[Pick(20 mm, 10 mm, 6 mm, 0, 0, 1)]'), [0.02, 0.01, 0.006]));
  assert.ok(close(lastPickWithUnits('[Pick(1 mm, 2 mm, 3 mm), Pick(4 cm, 5 cm, 6 cm)]'), [0.04, 0.05, 0.06]));
  const picks = parseWithUnits('[Pick(20 mm, 10 mm, 6 mm, 0, 0, 1), Pick(0.03, 0.01, 0.006, 0, 1, 0)]');
  assert.equal(picks.length, 2);
  assert.ok(close(picks[0].point, [0.02, 0.01, 0.006]) && close(picks[0].direction, [0, 0, 1]) && close(picks[1].point, [0.03, 0.01, 0.006]));
}

test('an edge pick that lands on a face just inside a rim takes the nearest drawn edge within a few pixels', async () => {
  const { nearestSegmentOnScreen, EDGE_NEAR_FACE_PX } = await import('./src/featurePicking.js');
  const segments = [[[0, 0], [100, 0]], null, [[0, 20], [100, 20]]];
  assert.deepEqual(nearestSegmentOnScreen(segments, [50, 4]), { index: 0, t: 0.5, gap: 4 });
  assert.equal(nearestSegmentOnScreen(segments, [50, 17]).index, 2);
  assert.equal(nearestSegmentOnScreen(segments, [50, 10]), null);   // 10 px from both: too far for either
  assert.equal(EDGE_NEAR_FACE_PX, 6);
  assert.equal(nearestSegmentOnScreen([[[0, 0], [0, 0]]], [3, 4]).gap, 5);   // a segment of no length is its point
  // a single point field: a click replaces it, and Remove last empties it
  assert.equal(countPicks('Pick(0.01, 0, 0, 0, 0, 1)'), 1);
  assert.equal(dropLastPick('Pick(0.01, 0, 0, 0, 0, 1)'), '');
  assert.match(addPick('Pick(0.01, 0, 0, 0, 0, 1)', 'Point', [0.02, 0, 0], [0, 0, 1]), /^Pick\(0\.02/);
});
