// Audit PF-006 (2026-12-08): Hole Wizard's panel in two parts, Type and Positions, and the Positions list taking clicks on faces as `at` does.
import assert from 'node:assert/strict';
import test from 'node:test';
import { layoutRows, panelGroupsFor, rowShown } from './src/extrudeGroups.js';
import { wizardPrompt, wizardStepsFor } from './src/featureGuide.js';
import { pickKeepsDirection, pickOnlyFor, pickSnapFor, pointFieldKind } from './src/moduleCommands.js';

const WIZARD = 'Geometry.Hardware.HoleWizard';
const ROWS = ['solid', 'at', 'size', 'kind', 'fit', 'point', 'depth', 'diameter', 'head', 'nearSink', 'farSink', 'positions'].map(name => ({ name }));

test('the Hole Wizard panel has a Type part and a Positions part', () => {
  assert.deepEqual(panelGroupsFor(WIZARD).map(group => group.label), ['Type', 'Positions']);
  const [loose, type, positions] = layoutRows(WIZARD, ROWS);
  assert.deepEqual(type.rows.map(row => row.name), ['kind', 'size', 'diameter', 'depth']);
  assert.deepEqual(positions.rows.map(row => row.name), ['solid', 'at', 'positions']);
  assert.ok(loose.rows.some(row => row.name === 'nearSink'));      // the rest is left to More
  for (const name of ['kind', 'at', 'positions']) assert.equal(rowShown(WIZARD, name, () => ''), true);   // both parts are always open
  assert.equal(panelGroupsFor('Geometry.Hardware.IsoHoleSeries'), null);
});

test('positions is a step of the wizard with its own line', () => {
  assert.ok(wizardStepsFor(WIZARD).includes('positions'));
  assert.match(wizardPrompt('positions'), /click each one/);
});

test('each position is a click on a face, snapped to a round edge centre and keeping the face direction', () => {
  assert.equal(pointFieldKind('List<Point>'), 'list');
  assert.equal(pickOnlyFor(WIZARD, 'positions'), 'face');
  assert.equal(pickSnapFor(WIZARD, 'positions'), 'centre');
  assert.equal(pickKeepsDirection(WIZARD, 'positions'), true);
  assert.equal(pickOnlyFor('Geometry.Solids.Box', 'positions'), null);   // only the wizard's positions
});
