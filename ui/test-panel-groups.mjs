// Audit PF-010 (2026-12-08): rows that belong together sit in a group; an optional group has a tick in its title and is ticked open.
// Run: node test-panel-groups.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { PANEL_GROUPS, groupOn, groupValues, groupedNames, groupsFor } from './src/panelGroups.js';
import { panelGroupsFor } from './src/extrudeGroups.js';

const PATTERN = [{ name: 'solid', type: 'Solid', required: true }, { name: 'count', type: 'Integer', default: '3' }, { name: 'spacing', type: 'Length', default: '10 mm' },
  { name: 'count2', type: 'Integer', default: '1' }, { name: 'spacing2', type: 'Length', default: '10 mm' }, { name: 'nx2', type: 'Real', default: '0' }];

test('a class gets the groups whose inputs it has, with its own row objects', () => {
  const groups = groupsFor('Geometry.Operations.LinearFeaturePattern', PATTERN);
  assert.deepEqual(groups.map(group => group.id), ['direction2']);
  assert.deepEqual(groups[0].rows.map(row => row.name), ['count2', 'spacing2', 'nx2']);
  assert.equal(groups[0].optional, true);
  assert.deepEqual([...groupedNames(groups)], ['count2', 'spacing2', 'nx2']);
  assert.deepEqual(groupsFor('Geometry.Solids.Box', [{ name: 'size', type: 'Length' }]), []);
});

test('a group kept to classes stays there, and a required input is never folded into a group', () => {
  const fillet = [{ name: 'corner', type: 'String' }, { name: 'tangentChain', type: 'Boolean', default: 'true' }];
  assert.deepEqual(groupsFor('Geometry.Operations.FilletEdges', fillet).map(group => group.id), ['fillet-options']);
  assert.deepEqual(groupsFor('Geometry.Operations.ChamferEdges', fillet), []);
  assert.deepEqual(groupsFor('X.Y', [{ name: 'fromPlane', type: 'List<Plane>', required: true }]), []);
});

test('an optional group starts ticked when a row has a value, and unticking clears its rows', () => {
  const [group] = groupsFor('Geometry.Operations.LinearFeaturePattern', PATTERN);
  assert.equal(groupOn(group, {}), false);
  assert.equal(groupOn(group, { count2: '2' }), true);
  assert.deepEqual(groupValues(group, false), { count2: '', spacing2: '', nx2: '' });
  assert.deepEqual(groupValues(group, true), {});
});

test('a group with a switch input sets it with the tick and does not show it as a row', () => {
  const table = [{ id: 'thin', title: 'Thin feature', rows: ['thickness'], optional: true, switch: 'thin' }];
  const [group] = groupsFor('Geometry.Solids.Extrude', [{ name: 'thin', type: 'Boolean', default: 'false' }, { name: 'thickness', type: 'Length', default: '1 mm' }], table);
  assert.deepEqual(group.rows.map(row => row.name), ['thickness']);
  assert.deepEqual([...groupedNames([group])], ['thickness', 'thin']);
  assert.equal(groupOn(group, { thickness: '2 mm' }), false);
  assert.equal(groupOn(group, { thin: 'true' }), true);
  assert.deepEqual(groupValues(group, true), { thin: 'true' });
  assert.deepEqual(groupValues(group, false), { thickness: '', thin: '' });
});

// A class with groups of its own in extrudeGroups.js (the unified Extrude, Revolve) uses only those; ExtrudeDrafted and FeatureExtrude have none
// there, so their folded options live here (tool guide re-check TG-205, TG-212, 2026-12-09)
test('the table is generic: no group is kept to a class that has its own groups in extrudeGroups.js', () => {
  for (const group of PANEL_GROUPS) assert.ok(!(group.classes || []).some(name => panelGroupsFor(name)), group.id);
  assert.ok(!PANEL_GROUPS.some(group => (group.classes || []).includes('Extrude')));
});

test('the feature panel draws the groups and keeps their rows out of the steps and More', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const groups = wizardSteps \|\| classGroups \? \[\] : groupsFor\(module\.class, rows\)/);
  assert.match(form, /rows\.filter\(row => !inGroup\.has\(row\.name\) && isStep\(row\)/);
  assert.match(form, /const extras = rows\.filter\(row => !steps\.includes\(row\) && !inGroup\.has\(row\.name\)\)/);
  assert.match(form, /<input type="checkbox" aria-label=\{group\.title\} checked=\{on\} onChange=\{event => tickGroup\(group, event\.target\.checked\)\} \/>/);
});

// Hands-on HS-01 (2026-12-08): Edge flange showed all 19 rows open, Hem 12. The rows are read from the library classes themselves, so a new input
// added to either class shows up here.
const classRows = file => {
  const text = readFileSync(new URL(`../model_library/Standard Library/Geometry/12SheetMetal/${file}.mt`, import.meta.url), 'utf8');
  const config = text.slice(text.indexOf('parameters {'));
  return [...config.matchAll(/parameter (\S+) (\w+)([^;]*);/g)].map(([, type, name, rest]) => ({ name, type, required: /\brequired\b/.test(rest), default: /default (.+?)(?:$| optional)/.exec(rest)?.[1] }));
};

test('Edge flange and Hem fold their relief, insets, position, corner and other rows away, leaving the common case', () => {
  const flange = classRows('EdgeFlange'), hem = classRows('Hem');
  assert.equal(flange.length, 27);   // + kFactor, reliefRatio, lengths, upTo (audit SM-008, SM-017, SM-018), upToFace, upToSolid, merge (TR-049)
  const left = (cls, rows) => { const grouped = groupedNames(groupsFor(cls, rows)); return rows.filter(row => !grouped.has(row.name)).map(row => row.name); };
  assert.deepEqual(left('Geometry.SheetMetal.EdgeFlange', flange), ['sheet', 'at', 'length', 'angle', 'bendRadius']);
  assert.deepEqual(left('Geometry.SheetMetal.Hem', hem), ['sheet', 'at', 'length', 'gap', 'style']);
  const flangeGroups = groupsFor('Geometry.SheetMetal.EdgeFlange', flange);
  assert.deepEqual(flangeGroups.map(group => group.title), ['Insets', 'Relief', 'Corners', 'Position', 'Taper and outline', 'Length per edge', 'Bend allowance']);
  assert.ok(flangeGroups.every(group => !group.optional));   // plain groups: folded until opened, nothing is cleared (ModuleForm's groupOpen)
  // names that other classes use for other things stay theirs
  assert.deepEqual(groupsFor('Geometry.Solids.Box', [{ name: 'corner', type: 'Point', default: 'Origin.O' }]), []);
  assert.deepEqual(groupsFor('Geometry.Profiles.CircularSection', [{ name: 'position', type: 'String', default: '"centre"' }, { name: 'radius', type: 'Length', default: '1 mm' }]), []);
});
