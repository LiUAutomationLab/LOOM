import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { flipArrowFor, flippedText, pickArrowFor, valueHandleFor } from './src/moduleCommands.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

// Audit SM-003 (2026-12-08): no flange length handle, and the bend arrow drawn while picking could not be clicked.
test('a flange length is a handle at the last edge clicked', () => {
  for (const cls of ['Geometry.SheetMetal.EdgeFlange', 'Geometry.SheetMetal.MiterFlange', 'Geometry.SheetMetal.Hem', 'Geometry.SheetMetal.Jog']) {
    const handle = valueHandleFor(cls);
    assert.equal(handle?.field, 'length', cls);
    assert.equal(handle.anchor, 'pick', cls);
    assert.ok(handle.min > 0, `${cls}: a drag never writes a length the kernel refuses`);
    assert.equal(pickArrowFor(cls, 'at'), 'flange', cls);
  }
  assert.equal(valueHandleFor('Geometry.SheetMetal.Jog', 'height').field, 'height');
});
test('the bend arrow of an Edge flange is a button that turns flip over', () => {
  assert.ok(flipArrowFor('Geometry.SheetMetal.EdgeFlange'));
  assert.ok(flipArrowFor('Geometry.SheetMetal.Hem'), 'a hem turns over too (audit SM-019)');
  assert.ok(!flipArrowFor('Geometry.SheetMetal.Jog'), 'a jog has no flip input');
  assert.equal(flippedText(''), 'true');
  assert.equal(flippedText('false'), 'true');
  assert.equal(flippedText(' true '), 'false');
  const view = source('ThreeWireframe.jsx'), form = source('ModuleForm.jsx');
  assert.match(view, /if \(onFlipArrow\(event\)\) \{[^}]*mt-flange-flip-click/, 'a click on the arrow is a flip, before it is a pick');
  assert.match(view, /window\.addEventListener\('mt-flange-flip-state', onFlipState\)/);
  assert.match(view, /window\.removeEventListener\('mt-flange-flip-state', onFlipState\)/);
  assert.match(form, /window\.addEventListener\('mt-flange-flip-click', onFlip\)/);
  assert.match(form, /flip: flippedText\(previous\.flip\)/);
});

// Audit SM-005 (2026-12-08): the flat pattern was only a module; Sheet > Flatten shows it without changing the model.
test('Flatten is a per-file display toggle sent to the server as a header', async () => {
  const store = new Map();
  globalThis.localStorage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, String(value)) };
  const { sheetFlatFor, sheetFlatHeader, toggleSheetFlat } = await import('./src/sheetFlat.js');
  const path = 'User Library/Tray/Tray.mt';
  assert.equal(sheetFlatFor(path), false);
  assert.equal(toggleSheetFlat(path), true);
  assert.deepEqual(sheetFlatHeader(`/api/library/workspace?path=${encodeURIComponent(path)}`), { 'X-Sheet-Flat': '1' });
  assert.deepEqual(sheetFlatHeader('/api/library/x', JSON.stringify({ source_path: path })), { 'X-Sheet-Flat': '1' });
  assert.deepEqual(sheetFlatHeader('/api/library/workspace?path=Other.mt'), {}, 'only the file it was turned on for');
  assert.equal(toggleSheetFlat(path), false);
  assert.deepEqual(sheetFlatHeader(`/api/library/workspace?path=${encodeURIComponent(path)}`), {});
  const map = source('commandMap.js'), actions = source('actions.js'), model = source('model.js'), workspace = source('LibraryWorkspace.jsx');
  assert.match(map, /label: 'Flatten', icon: 'Layers2', action: 'sheet:flatten'/);
  assert.match(actions, /action === 'sheet:flatten'\) \{ fire\('mt-sheet-flatten'/);
  assert.match(model, /\.\.\.sheetFlatHeader\(path, request\.body\)/);
  assert.match(workspace, /addEventListener\('mt-sheet-flatten', onFlatten\)/);
});

// Audit AS-001 (2026-12-08): Mate, Mate many, Face mate, Constrain, Mate set and seven joints sat side by side; now one Mate with a type picker, and
// two picks on two parts offer the mates that fit them.
test('the mates and joints are one Mate split button whose kinds are the old commands', async () => {
  const { COMMAND_TABS } = await import('./src/commandMap.js');
  const { groupCommands } = await import('./src/ribbonMenu.js');
  const joints = COMMAND_TABS.find(tab => tab.id === 'assemble').panels.find(panel => panel.label === 'Change');
  const mate = joints.commands.filter(command => command.group === 'Mate');
  assert.deepEqual(mate.map(command => command.class.split('.').pop()), ['MateSolid', 'MateSolids', 'RigidJoint', 'RevoluteJoint', 'SliderJoint', 'CylindricalJoint',
    'BallJoint', 'PlanarJoint', 'PinSlotJoint', 'MateFaces', 'Constrain', 'MateSet',
    'Constrain', 'Constrain', 'Constrain', 'Constrain', 'Constrain', 'PathMate', 'UniversalJoint', 'GeneralJoint']);   // round 3: the advanced mates and two joints (AS-001, AS-009)
  assert.ok(mate.every(command => command.kind), 'each kind has its words in the Kind row');
  const buttons = groupCommands(joints.commands);
  assert.equal(buttons.filter(item => item.group === 'Mate').length, 1);
  assert.equal(buttons.find(item => item.group === 'Mate').main.class, 'Geometry.Assembly.MateSolid', 'Mate (key J) is the button');
  assert.ok(buttons.length <= 10, `${buttons.length} buttons in Change`);
});
test('quick mates offer only the mates that fit the two picks, the likely one first', async () => {
  const { quickMateInsert, quickMateKinds, quickMatePair } = await import('./src/quickMates.js');
  const face = (normal, solid) => ({ kind: 'face', facts: { planar: true, normal }, at: [0, 0, 0.01], way: normal, solid });
  const rim = solid => ({ kind: 'edge', facts: { shape: 'circle', normal: [0, 0, 1], radius: 0.005 }, at: [0.005, 0, 0], way: [0, 1, 0], solid });
  const line = (direction, solid) => ({ kind: 'edge', facts: { shape: 'line', direction }, at: [0, 0, 0], way: direction, solid });
  const ids = (a, b) => quickMateKinds(a, b).map(row => row.id);
  assert.equal(ids(face([0, 0, 1], 'a.solid'), face([0, 0, -1], 'b.solid'))[0], 'coincident');
  assert.equal(ids(face([0, 0, 1], 'a.solid'), face([1, 0, 0], 'b.solid'))[0], 'perpendicular');
  assert.equal(ids(face([0, 0, 1], 'a.solid'), face([0, 0.5, 0.866], 'b.solid'))[0], 'angle');
  assert.deepEqual(ids(rim('pin.solid'), rim('plate.solid')).slice(0, 2), ['concentric', 'hinge']);
  assert.ok(!ids(face([0, 0, 1], 'a.solid'), face([0, 0, 1], 'b.solid')).includes('concentric'), 'no concentric for two flat faces');
  assert.equal(ids(line([1, 0, 0], 'a.solid'), face([0, 0, 1], 'b.solid'))[0], 'coincident');
  assert.deepEqual(quickMateKinds({ kind: 'vertex', facts: { point: [0, 0, 0] } }, face([0, 0, 1], 'b.solid')), []);
  assert.equal(quickMatePair([face([0, 0, 1], 'a.solid'), face([0, 0, 1], 'a.solid')]), null, 'two picks on one part are not a mate');
  assert.equal(quickMatePair([face([0, 0, 1], 'a.solid')]), null);
  const coincident = quickMateInsert(face([0, 0, 1], 'lid.solid'), face([0, 0, -1], 'box.solid'), 'coincident');
  assert.equal(coincident.class, 'Geometry.Joints.Constrain');
  assert.deepEqual({ solid: coincident.bindings.solid, parent: coincident.bindings.parent, kind: coincident.bindings.kind, flip: coincident.bindings.flip, fromEntity: coincident.bindings.fromEntity },
    { solid: 'lid.solid', parent: 'box.solid', kind: '"coincident"', flip: 'false', fromEntity: '"face"' });
  assert.match(coincident.bindings.fromPoint, /^Pick\(0, 0, 0\.01, 0, 0, 1\)$/);
  assert.equal(quickMateInsert(face([0, 0, 1], 'a.solid'), face([0, 0, 1], 'b.solid'), 'flush').bindings.flip, 'true');
  assert.equal(quickMateInsert(face([0, 0, 1], 'a.solid'), face([0, 0, 1], 'b.solid'), 'flush', { flip: true }).bindings.flip, 'false', 'Flip turns flush back to against');
  assert.equal(quickMateInsert(rim('pin.solid'), rim('plate.solid'), 'concentric').bindings.kind, '"concentric"');
  assert.equal(quickMateInsert(rim('pin.solid'), rim('plate.solid'), 'concentric', { lock: true }).bindings.lockTurn, 'true', 'Lock rotation');
  assert.equal(quickMateInsert(rim('pin.solid'), rim('plate.solid'), 'hinge').class, 'Geometry.Joints.RevoluteJoint');
  const tools = source('EntityTools.jsx'), view = source('ThreeWireframe.jsx');
  assert.match(tools, /new CustomEvent\('mt-insert-module', \{ detail: made \}\)/);
  assert.match(view, /\.\.\.partOf\(mesh\)/, 'the picks carry the part they are on');
});
