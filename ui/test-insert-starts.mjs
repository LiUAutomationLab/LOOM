// What a new tool starts with where the class default keeps older files as they were (audit TR-011, TR-017, TR-035, TR-037), and the buttons of the new tools.
import test from 'node:test';
import assert from 'node:assert/strict';
import { prefillBindings, COMMAND_TABS } from './src/commandMap.js';

const entry = (name, inputs) => ({ class: `Geometry.Weldments.${name}`, inputs: inputs.map(input => ({ name: input, type: 'Boolean' })) });

test('a new cap, plate, member and weld start with the switch on; a class without the row is left alone', () => {
  assert.equal(prefillBindings(entry('EndCap', ['separate'])).separate, 'true');
  assert.equal(prefillBindings(entry('BasePlate', ['separate'])).separate, 'true');
  assert.equal(prefillBindings(entry('StructuralMember', ['radii'])).radii, 'true');
  assert.equal(prefillBindings(entry('GrooveWeld', ['cut'])).cut, 'true');
  assert.equal(prefillBindings(entry('PlugWeld', ['cut'])).cut, 'true');
  assert.deepEqual(prefillBindings(entry('EndCap', ['inset'])), {});
});

test('a bolted joint does not guess which beam or column it joins (TR-029)', () => {
  const bodies = [{ type: 'Solid', text: 'low.solid' }, { type: 'Solid', text: 'high.solid' }];
  const joint = (name, ports) => ({ class: `Geometry.Weldments.${name}`, inputs: ports.map(port => ({ name: port, type: 'Solid', required: true })) });
  assert.deepEqual(prefillBindings(joint('SpliceJoint', ['member', 'other']), bodies), {});
  assert.deepEqual(prefillBindings(joint('EndPlateJoint', ['support']), bodies), {});
  assert.deepEqual(prefillBindings(joint('ClipAngleJoint', ['support']), bodies), {});
});

test('the new tools and lists have a button', () => {
  const all = COMMAND_TABS.flatMap(tab => (tab.panels || []).flatMap(panel => panel.commands || []));
  for (const found of ['Geometry.Weldments.SpotWelds', 'Geometry.SheetMetal.ClinchFasteners', 'Geometry.SheetMetal.SheetCorner', 'Geometry.Hardware.Rivets', ...['EndPlateJoint', 'SpliceJoint', 'ClipAngleJoint', 'BondLayer', 'Ladder', 'Handrail', 'StairFlight'].map(name => `Geometry.Weldments.${name}`)]) assert.ok(all.some(command => command.class === found), found);
  for (const found of ['rules:profiles', 'export:cutlistparts', 'export:weldpoints']) assert.ok(all.some(command => command.action === found), found);
});
