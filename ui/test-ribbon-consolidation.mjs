// Audit X-003 (2026-12-08): one ribbon button per job. Kinds of one job are one split button (a shared `group`), and a command sits on
// one tab of a workspace; every class that left a tab is still on the ribbon somewhere, so old files and search still find it.
import assert from 'node:assert/strict';
import test from 'node:test';
import { COMMAND_TABS, WORKSPACES } from './src/commandMap.js';
import { groupCommands } from './src/ribbonMenu.js';

const tab = id => COMMAND_TABS.find(item => item.id === id);
const panel = (id, label) => tab(id).panels.find(item => item.label === label);
const keyOf = command => (command.class ? `${command.class}${command.bindings ? JSON.stringify(command.bindings) : ''}` : command.action);
// the same command twice in one panel is checked below (it must be one split button: Capture and Revert position open one dialog)
const panelsOf = where => new Set(where.map(place => place.split('/').slice(0, 2).join('/')));
const placesOf = tabIds => {
  const seen = new Map();
  for (const id of tabIds) for (const item of tab(id).panels) for (const command of item.commands) {
    if (command.shared || (!command.class && !command.action)) continue;   // another tab's button shown here too (its home is that tab); planned buttons
    const key = keyOf(command);
    seen.set(key, [...(seen.get(key) || []), `${id}/${item.label}/${command.label}`]);
  }
  return seen;
};

test('X-003: the core Design tabs hold each command once (the Sketch tab keeps one Plane button)', () => {
  const design = WORKSPACES.find(item => item.id === 'design');
  const core = design.tabs.filter(id => !design.optional.includes(id));
  // a sketch starts on a plane: the Sketch tab's Plane button repeats the Reference tab's plane kinds; Axis and Line are the same class for two jobs
  const allowed = new Set(['Geometry.Planes.StandardPlane', 'Geometry.Planes.OffsetPlane', 'Geometry.Planes.AnglePlane', 'Geometry.Planes.PlaneThroughPoint', 'Geometry.Curves.TwoPointLine']);
  const twice = [...placesOf(core)].filter(([key, where]) => where.length > 1 && !allowed.has(key) && panelsOf(where).size > 1).map(([key, where]) => `${key}: ${where.join(', ')}`);
  assert.deepEqual(twice, []);
});

test('X-003: in Analysis and Review the tabs do not repeat each other', () => {
  const allowed = new Set(['view:iso']);   // View > Home is the isometric view as well
  const review = ['analysis', 'review'].flatMap(id => WORKSPACES.find(item => item.id === id).tabs).filter(id => tab(id));
  const twice = [...placesOf(review)].filter(([key, where]) => where.length > 1 && !allowed.has(key) && panelsOf(where).size > 1);
  assert.deepEqual(twice.map(([key, where]) => `${key}: ${where.join(', ')}`), []);
});

test('X-003: two buttons for one command in a panel are one split button', () => {
  const modelling = new Set(['design', 'analysis', 'review'].flatMap(id => WORKSPACES.find(item => item.id === id).tabs));   // the model's tools (the Optimise and Simulation tabs open pages, not commands)
  for (const item of COMMAND_TABS.filter(entry => modelling.has(entry.id))) for (const box of item.panels) {
    const byKey = new Map();
    for (const command of box.commands) if (command.class || command.action) byKey.set(keyOf(command), [...(byKey.get(keyOf(command)) || []), command]);
    for (const [key, commands] of byKey) if (commands.length > 1 && key !== 'view:iso')   // View > Home is a view of its own that is the isometric one today
      assert.ok(commands.every(command => command.group && command.group === commands[0].group), `${item.id}/${box.label}: ${key} is ${commands.map(command => command.label).join(' and ')}, not one split button`);
  }
});

test('X-003: a split button never lists one class twice without different settings (its Kind row needs one row per class)', () => {
  for (const item of COMMAND_TABS) for (const box of item.panels) for (const group of groupCommands(box.commands).filter(entry => entry.group)) {
    const classes = group.members.filter(command => command.class).map(keyOf);
    assert.equal(new Set(classes).size, classes.length, `${item.id}/${box.label}/${group.group}`);
  }
});

test('X-003: one top-level button per job where there were several', () => {
  const topLevel = (id, label, match) => groupCommands(panel(id, label).commands).filter(item => item.members.some(match)).length;
  assert.equal(topLevel('sheetmetal', 'Output', command => /^(export:dxf|sheet:flat-export)/.test(command.action || '')), 1, 'Sheet > Flat: one Export DXF');   // audit SM-014: the dialog is the one entry
  assert.equal(topLevel('insert', 'Bring in', command => /Import\.Import|ImportSurfaceFile|InsertMesh|InsertPointCloud|app:import/.test(command.class || command.action || '')), 1, 'Insert > Files: one Import');
  assert.equal(groupCommands(panel('insert', 'Bring in').commands)[0].main.action, 'app:import', 'the Import button opens the any-file import first (File > Import, STEP too)');
  assert.equal(topLevel('insert', 'Output', command => /^(app:export|export:st)/.test(command.action || '')), 1, 'Insert > Output: one Export');
  assert.equal(topLevel('make', 'Output', command => /^(app:export|export:(step|stl|3mf))$/.test(command.action || '')), 1, 'Make > Files: one Export');
  assert.equal(topLevel('inspect', 'Measure', command => /section:(x|y|z)$|inspect:section/.test(command.action || '')), 1, 'Inspect > Section: one Section');
  assert.equal(topLevel('model', 'Make', command => /Revolve(Profile)?$/.test(command.class || '') && !/Cut/.test(command.class || '')), 1, 'Solid > Create: Revolve and Feature revolve are one Revolve');
  assert.equal(topLevel('drilling', 'Make', command => /Hole/.test(command.class || '')), 1, 'Drilling > Holes: one Hole');
  assert.equal(topLevel('assemble', 'Make', command => /Hardware\.Iso/.test(command.class || '')), 1, 'Assemble > Components: one Fastener');
  assert.ok(!tab('insert').panels.some(item => item.label === 'Library'), 'Insert > Library repeated Assemble and Solid; its parts moved there');
  assert.ok(!tab('geometry').panels.some(item => item.label === 'Planes'), 'Reference > Planes went into the Plane button');
});

test('X-003: every class and action that left a tab is still on the ribbon', () => {
  const everywhere = new Set(COMMAND_TABS.flatMap(item => item.panels.flatMap(box => box.commands.map(command => command.class || command.action))));
  const moved = ['Geometry.Curves.TwoPointLine', 'Geometry.Curves.Arc3D', 'Geometry.Points.PointXYZ', 'Geometry.Curves.SplineCurve', 'Geometry.Curves.Spiral',
    'Geometry.Curves.NormalProjectCurve', 'Geometry.Curves.IntersectionCurve', 'Geometry.Curves.IsoCurve', 'Geometry.Curves.FitMeshFileSection', 'sketch:sketch3d',
    'Geometry.Planes.StandardPlane', 'Geometry.Planes.PlaneThroughPoint', 'app:library-open', 'Geometry.Hardware.StandardPart', 'Geometry.Hardware.IsoFastenerStack',
    'Geometry.Hardware.IsoScrew', 'Geometry.Hardware.IsoHexBolt', 'Geometry.Hardware.IsoNut', 'Geometry.Hardware.IsoWasher', 'module:edit', 'Geometry.Solids.Sprocket',
    'Geometry.Solids.HollowTube', 'Geometry.Assembly.SolidSpaceFrame', 'Geometry.Assembly.DiagridOnSurface', 'sketch:edit-canvas', 'sketch:insert-dxf', 'sketch:insert-svg',
    'sketch:insert-aerofoil', 'parameters:drive', 'Geometry.Joints.ContactSet', 'inspect:bom', 'export:pdf', 'inspect:properties', 'Geometry.SheetMetal.ConvertToSheet'];
  assert.deepEqual(moved.filter(key => !everywhere.has(key)), []);
});

test('Analysis works out one state of the model, strength and heat too; Simulation holds what moves (2026-12-24)', () => {
  const actions = space => new Set(WORKSPACES.find(item => item.id === space).tabs.flatMap(id => tab(id).panels.flatMap(box => box.commands.map(command => command.action))));
  const analysis = actions('analysis'), simulation = actions('simulation');
  for (const action of ['inspect:stability', 'inspect:interference', 'inspect:thickness', 'inspect:zebra', 'solid:check', 'frame:check', 'thermal:check', 'fatigue:check']) { assert.ok(analysis.has(action), action); assert.ok(!simulation.has(action), action); }
  for (const action of ['motion:clashes', 'motion:drop', 'motion:sweep', 'motion:try:explode']) { assert.ok(simulation.has(action), action); assert.ok(!analysis.has(action), action); }
});
