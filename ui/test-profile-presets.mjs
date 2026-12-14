import assert from 'node:assert/strict';
import test from 'node:test';
import { PRESETS, presetValues, profileList } from './src/profilePresets.js';
import { BY_ID, applyProfile, defaultValues } from './src/settings.js';
import { effectiveKeys } from './src/keybindings.js';

const commands = [
  { id: 'pickmode:face', label: 'Pick faces', defaults: ['Shift+F'] }, { id: 'pickmode:edge', label: 'Pick edges', defaults: ['Shift+E'] }, { id: 'pickmode:vertex', label: 'Pick corners', defaults: ['Shift+V'] },
  { id: 'insert:Mirror', label: 'Mirror', defaults: ['X'] }, { id: 'insert:Extrude', label: 'Extrude', defaults: ['E'] }, { id: 'visibility:toggle', label: 'Show or hide body', defaults: ['V'] }, { id: 'fit', label: 'Fit', defaults: ['F6'] },
];

test('every setting a preset sets exists, is part of a profile, and takes the value', () => {
  for (const preset of PRESETS) {
    const values = presetValues(preset, { commands });
    for (const [id, value] of Object.entries(values)) { const row = BY_ID.get(id); assert.ok(row, `${preset.name}: ${id} exists`); assert.equal(row.scope, 'profile', `${preset.name}: ${id} travels with a profile`); }
  }
});

test('Teaching and Laptop change the look only, and differ from each other', () => {
  const teaching = presetValues(PRESETS.find(p => p.name === 'Teaching'), { commands }), laptop = presetValues(PRESETS.find(p => p.name === 'Laptop'), { commands });
  assert.equal(teaching['appearance.scale'], '125'); assert.equal(laptop['appearance.scale'], '90');
  assert.equal(teaching['appearance.codeSize'], 'large'); assert.equal(laptop['appearance.codeSize'], 'small');
  assert.ok(!('shortcuts.bindings' in teaching));
  assert.ok(!('design.units' in laptop), 'units are the design, not the screen');
});

test('SolidWorks keys gives X, E and V to the picks and takes them from the commands that had them', () => {
  const overrides = presetValues(PRESETS.find(p => p.name === 'SolidWorks keys'), { commands })['shortcuts.bindings'];
  const keys = id => effectiveKeys(commands.find(c => c.id === id), overrides);
  assert.deepEqual(keys('pickmode:face'), ['X']); assert.deepEqual(keys('pickmode:edge'), ['E']); assert.deepEqual(keys('pickmode:vertex'), ['V']);
  assert.deepEqual(keys('insert:Mirror'), []); assert.deepEqual(keys('insert:Extrude'), []); assert.deepEqual(keys('visibility:toggle'), []);
  assert.deepEqual(keys('fit'), ['F6', 'F'], 'Fit keeps F6 and gains the SolidWorks F (audit PF-040)');
});

test('Default puts the keys and the look back, and applying a preset leaves other settings alone', () => {
  const swKeys = presetValues(PRESETS[1], { commands });
  const changed = applyProfile({ ...defaultValues(), 'appearance.scale': '150', 'design.units': 'in' }, { values: { ...presetValues(PRESETS[0], { commands }), ...swKeys } });
  assert.equal(changed['appearance.scale'], '100'); assert.equal(changed['design.units'], 'in');
  assert.deepEqual(presetValues(PRESETS[0], { commands })['shortcuts.bindings'], {});
});

test('the list shows ready-made profiles first, and a saved profile of the same name replaces the ready-made one', () => {
  const saved = [{ name: 'Laptop', values: { 'appearance.scale': '75' } }, { name: 'Lab PC', values: {} }];
  const rows = profileList({ saved, commands });
  assert.deepEqual(rows.map(row => row.name), ['Default', 'SolidWorks keys', 'Teaching', 'Laptop', 'Lab PC']);
  assert.equal(rows.find(row => row.name === 'Laptop').builtIn, false);
  assert.equal(rows.find(row => row.name === 'Laptop').values['appearance.scale'], '75');
  assert.equal(rows.find(row => row.name === 'Teaching').builtIn, true);
});
