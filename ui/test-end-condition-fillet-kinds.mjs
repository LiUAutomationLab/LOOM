// The Extrude "End condition" and Fillet "Kind" selects of the feature panel list the new kinds (Up to a vertex, Up to a body, Multiple radius, Face fillet,
// Full round, Setback corner), each opening the class that does it, and the picks of those classes land on the right thing. Ribbon.jsx builds the select
// from the commands of one group that the catalog knows (entry set); this reads the same data.
import assert from 'node:assert/strict';
import test from 'node:test';
import { buildRibbon } from './src/commandMap.js';
import { pickOnlyFor } from './src/moduleCommands.js';

const classes = [
  'ExtrudeClosedProfile', 'ExtrudeToFace', 'ExtrudeToPoint', 'ExtrudeToBody', 'FilletEdges', 'FilletEdgesVariable', 'FilletMultiRadius', 'FilletBetweenFaces', 'FilletFullRound', 'FilletSetback',
].map(name => ({ class: `Geometry.${/^Extrude/.test(name) ? 'Solids' : 'Operations'}.${name}`, inputs: [], outputs: [] }));

// The kinds of the group a class is in, as Ribbon.jsx kindsFor lists them.
function kindsOf(cls) {
  const tabs = buildRibbon(classes);
  for (const tab of tabs) for (const panel of tab.panels) {
    const mine = panel.commands.find(command => command.class === cls && command.group);
    if (mine) return panel.commands.filter(command => command.group === mine.group && command.entry).map(command => ({ class: command.class.split('.').pop(), label: command.kind || command.label }));
  }
  return [];
}

test('the End condition select offers Up to a vertex and Up to a body beside the existing kinds', () => {
  const kinds = kindsOf('Geometry.Solids.ExtrudeClosedProfile');
  const labels = kinds.map(kind => kind.label);
  for (const label of ['Blind', 'Up to a face', 'Up to a vertex', 'Up to a body']) assert.ok(labels.includes(label), `${label} in ${labels}`);
  assert.equal(kinds.find(kind => kind.label === 'Up to a vertex').class, 'ExtrudeToPoint');
  assert.equal(kinds.find(kind => kind.label === 'Up to a body').class, 'ExtrudeToBody');
});

test('the Fillet kinds offer Multiple radius, Face fillet, Full round and Setback corner', () => {
  const kinds = kindsOf('Geometry.Operations.FilletEdges');
  const byLabel = Object.fromEntries(kinds.map(kind => [kind.label, kind.class]));
  assert.deepEqual(byLabel, {
    'Constant radius': 'FilletEdges', 'Variable radius': 'FilletEdgesVariable', 'Multiple radius': 'FilletMultiRadius', 'Face fillet': 'FilletBetweenFaces',
    'Full round': 'FilletFullRound', 'Setback corner': 'FilletSetback',
  });
});

test('picks of the new fillet classes land on edges or faces', () => {
  assert.equal(pickOnlyFor('Geometry.Operations.FilletMultiRadius', 'at'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.FilletFullRound', 'at'), 'face');
  assert.equal(pickOnlyFor('Geometry.Operations.FilletBetweenFaces', 'atA'), 'face');
  assert.equal(pickOnlyFor('Geometry.Operations.FilletBetweenFaces', 'atB'), 'face');
});
