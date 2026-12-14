import assert from 'node:assert/strict';
import test from 'node:test';
import { barRow, barTarget, effectiveMarker, rolledNames, stepMarker } from './src/treeRollback.js';

const m = (name, cls = 'Geometry.Solids.Box', extra = {}) => ({ name, class: cls, ...extra });
// file order: a plane (not a feature), a sketch, an extrude, a suppressed fillet, a hole, a cut
const modules = [m('p1', 'Geometry.Planes.Offset'), m('sk', 'Geometry.Sketches.Sketch'), m('ex', 'Geometry.Solids.Extrude'),
  m('fl', 'Geometry.Operations.Fillet', { suppressed: true }), m('ho', 'Geometry.Operations.HoleSolid'), m('cu', 'Geometry.Operations.Cut')];

test('the marker on the last feature, a gone feature or none is the end', () => {
  assert.equal(effectiveMarker(modules, null), null);
  assert.equal(effectiveMarker(modules, 'cu'), null);
  assert.equal(effectiveMarker(modules, 'gone'), null);
  assert.equal(effectiveMarker(modules, 'ex'), 'ex');
});

test('everything after the marker in file order is rolled back, suppressed and planes too', () => {
  assert.deepEqual([...rolledNames(modules, 'ex')], ['fl', 'ho', 'cu']);
  assert.deepEqual([...rolledNames(modules, 'cu')], []);
  assert.deepEqual([...rolledNames(modules, null)], []);
});

test('a drag lands after the row in its lower half, before it in its upper half', () => {
  assert.equal(barTarget(modules, 'ex', true), 'ex');
  assert.equal(barTarget(modules, 'ex', false), 'sk');
  assert.equal(barTarget(modules, 'ho', false), 'ex', 'the suppressed fillet is skipped');
  assert.equal(barTarget(modules, 'fl', true), 'ex', 'on a suppressed row: the feature before it');
  assert.equal(barTarget(modules, 'cu', true), null, 'after the last feature: the end');
  assert.equal(barTarget(modules, 'sk', false), 'sk', 'never above the first feature');
  assert.equal(barTarget(modules, null, false, { above: true }), 'sk');
  assert.equal(barTarget(modules, null, false), null);
});

test('arrow keys, Home and End step through the features', () => {
  assert.equal(stepMarker(modules, null, 'ArrowUp'), 'ho');
  assert.equal(stepMarker(modules, 'ho', 'ArrowUp'), 'ex');
  assert.equal(stepMarker(modules, 'ex', 'ArrowDown'), 'ho');
  assert.equal(stepMarker(modules, 'ho', 'ArrowDown'), null);
  assert.equal(stepMarker(modules, 'ex', 'Home'), 'sk');
  assert.equal(stepMarker(modules, 'sk', 'ArrowUp'), 'sk');
  assert.equal(stepMarker(modules, 'sk', 'End'), null);
});

test('the bar is drawn under the marker row, or the last shown row before it', () => {
  const shown = new Set(['sk', 'ex', 'fl', 'ho', 'cu']);
  assert.equal(barRow(modules, 'ex', shown), 'ex');
  assert.equal(barRow(modules, null, shown), null);
  assert.equal(barRow(modules, 'ho', new Set(['sk', 'cu'])), 'sk');
  assert.equal(barRow(modules, 'sk', new Set(['cu'])), '');
});

test('the tip shows once, with the bar at the end and still, for three or more features', async () => {
  const { showRollTip } = await import('./src/treeRollback.js');
  assert.equal(showRollTip({ features: 3 }), true);
  assert.equal(showRollTip({ features: 2 }), false);
  assert.equal(showRollTip({ features: 5, seen: true }), false);
  assert.equal(showRollTip({ features: 5, rolled: true }), false);
  assert.equal(showRollTip({ features: 5, dragging: true }), false);
  assert.equal(showRollTip({ features: 5, filtering: true }), false);
});

test('a drag finds the row by height, so rows inside an open folder count; an open head stands for its first member', async () => {
  const { pointRow } = await import('./src/treeRollback.js');
  const rows = [{ module: 'sk', top: 0, bottom: 20 }, { module: 'ho', first: 'ex', open: true, top: 20, bottom: 40 },
    { module: 'ex', top: 40, bottom: 60 }, { module: 'ho', top: 60, bottom: 80 }, { module: 'cu', first: 'cu', open: false, top: 80, bottom: 100 }];
  assert.deepEqual(pointRow(rows, 5), { row: 'sk', lower: false });
  assert.deepEqual(pointRow(rows, 30), { row: 'ex', lower: false }, 'the bar under an open folder head goes before its first member');
  assert.deepEqual(pointRow(rows, 55), { row: 'ex', lower: true }, 'a row inside the folder');
  assert.deepEqual(pointRow(rows, 95), { row: 'cu', lower: true }, 'a closed head stands for its last member');
  assert.equal(pointRow(rows, 120), null);
  assert.equal(barTarget(modules, pointRow(rows, 30).row, pointRow(rows, 30).lower), 'sk');
});

test('an assembly: one marker across Components, Mates and Features, a bar where each section is cut', async () => {
  const { sectionBars } = await import('./src/treeRollback.js');
  // file order: c1, m1 (c1 fixed), c2, m2 (c2 onto c1), f1 (a feature), c3, m3
  const asm = ['c1', 'm1', 'c2', 'm2', 'f1', 'c3', 'm3'].map(name => m(name));
  const sections = { components: ['c1', 'c2', 'c3'], mates: ['m1', 'm2', 'm3'], features: ['f1'] };
  assert.deepEqual(sectionBars(asm, null, sections), { mates: null }, 'at the end: only the section holding the last row draws the bar');
  assert.deepEqual(sectionBars(asm, 'm2', sections), { components: 'c2', mates: 'm2' }, 'Components and Mates are cut; Features wholly rolled back draws none');
  assert.deepEqual(sectionBars(asm, 'f1', sections), { components: 'c2', mates: 'm2', features: 'f1' });
  assert.deepEqual(sectionBars(asm, 'c1', sections), { components: 'c1' }, 'Mates wholly rolled back');
  assert.deepEqual(rolledNames(asm, 'm2'), new Set(['f1', 'c3', 'm3']));
});
