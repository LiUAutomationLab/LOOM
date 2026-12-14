import assert from 'node:assert/strict';
import test from 'node:test';
import { applyPins, cleanPins, hasMenu, isPinned, menuItems, readPins, resetPanel, savePins, spaced, togglePin } from './src/ribbonMenu.js';
import { buildRibbon } from './src/commandMap.js';

const catalog = ['Geometry.Solids.Box', 'Geometry.Solids.Cylinder', 'Geometry.Solids.ExtrudeClosedProfile', 'Geometry.Solids.RevolveProfile', 'Geometry.Solids.GuidedLoft', 'Geometry.Solids.Sprocket', 'Geometry.Operations.HoleSolid', 'Geometry.Operations.RotateSolid', 'Geometry.Boolean.BooleanUnion']
  .map(cls => ({ class: cls, name: cls.split('.').pop(), summary: '', group: cls.split('.')[1], inputs: [] }));
const store = (initial = {}) => { const data = { ...initial }; return { getItem: key => (key in data ? data[key] : null), setItem: (key, value) => { data[key] = String(value); }, data }; };
const create = tabs => tabs.find(tab => tab.id === 'model').panels.find(panel => panel.label === 'Create');

test('a panel offers every library module of its kind, in name order, and unlisted panels have no menu', () => {
  // Create holds the cuts and Modify the booleans since the Model tab's groups were merged (Cut into Create, Combine into Modify)
  assert.deepEqual(menuItems('model/Create', catalog).map(row => row.name), ['Box', 'Cylinder', 'ExtrudeClosedProfile', 'GuidedLoft', 'HoleSolid', 'RevolveProfile', 'Sprocket']);
  assert.ok(menuItems('model/Modify', catalog).map(row => row.name).includes('BooleanUnion'));
  assert.equal(hasMenu('model/Cut'), false);
  assert.equal(hasMenu('model/Create'), true);
  assert.equal(hasMenu('view/Display'), false);
  assert.deepEqual(menuItems('view/Display', catalog), []);
});

test('pinning a module that is not on the ribbon adds it; unpinning removes it again', () => {
  const tabs = buildRibbon(catalog);
  let pins = togglePin({}, 'model/Create', 'Geometry.Solids.Sprocket', ['Geometry.Solids.ExtrudeClosedProfile', 'Geometry.Solids.RevolveProfile'], false);
  assert.deepEqual(pins, { 'model/Create': { add: ['Geometry.Solids.Sprocket'], hide: [] } });
  let panel = create(applyPins(tabs, pins, catalog));
  assert.equal(isPinned(panel, 'Geometry.Solids.Sprocket'), true);
  assert.equal(panel.commands.at(-1).label, 'Sprocket');
  assert.equal(spaced('SheetMetalFlange'), 'Sheet Metal Flange');
  assert.equal(spaced('Box'), 'Box');
  assert.equal(spaced('PlaneThroughPointNormal'), 'Plane Through Point Normal');
  pins = togglePin(pins, 'model/Create', 'Geometry.Solids.Sprocket', ['Geometry.Solids.ExtrudeClosedProfile'], true);
  assert.deepEqual(pins, {});
});

test('unpinning a default command hides it, and pinning it again brings it back', () => {
  const tabs = buildRibbon(catalog);
  const defaults = create(tabs).commands.map(command => command.class);
  let pins = togglePin({}, 'model/Create', 'Geometry.Solids.ExtrudeClosedProfile', defaults, true);
  assert.equal(isPinned(create(applyPins(tabs, pins, catalog)), 'Geometry.Solids.ExtrudeClosedProfile'), false);
  pins = togglePin(pins, 'model/Create', 'Geometry.Solids.ExtrudeClosedProfile', defaults, false);
  assert.deepEqual(pins, {});
  assert.equal(isPinned(create(applyPins(tabs, pins, catalog)), 'Geometry.Solids.ExtrudeClosedProfile'), true);
});

test('a pin for a module the library no longer has is ignored, and reset clears a panel', () => {
  const tabs = buildRibbon(catalog);
  const pins = { 'model/Create': { add: ['Geometry.Solids.Gone'], hide: [] } };
  assert.equal(create(applyPins(tabs, pins, catalog)).commands.length, create(tabs).commands.length);
  assert.deepEqual(resetPanel(pins, 'model/Create'), {});
});

test('saved pins survive a round trip, and junk is dropped', () => {
  const storage = store();
  savePins(storage, { 'model/Create': { add: ['A'], hide: ['B'] } });
  assert.deepEqual(readPins(storage), { 'model/Create': { add: ['A'], hide: ['B'] } });
  assert.deepEqual(readPins(store({ 'mt-ribbon-pins': 'not json' })), {});
  assert.deepEqual(cleanPins({ x: { add: [1, 'ok'], hide: 'no' }, y: 5, z: {} }), { x: { add: ['ok'], hide: [] } });
  assert.deepEqual(readPins(undefined), {});
});

test('commands sharing a group become one split button: the one used last shows, the others sit in its menu', async () => {
  const { groupCommands } = await import('./src/ribbonMenu.js');
  const commands = [{ label: 'Extrude', group: 'Extrude' }, { label: 'Revolve' }, { label: 'Extrude both ways', group: 'Extrude' }];
  const shown = groupCommands(commands);
  assert.deepEqual(shown.map(item => item.main.label), ['Extrude', 'Revolve']);
  assert.deepEqual(shown[0].members.map(member => member.label), ['Extrude', 'Extrude both ways']);
  assert.equal(groupCommands(commands, { Extrude: 'Extrude both ways' })[0].main.label, 'Extrude both ways');
});
