import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { choicesFor, framePickRow, framePickText, optionWords, typedAxisUnused } from './src/moduleCommands.js';
import { componentPartModule, componentRowItems } from './src/sceneContext.js';
import { fixedParts } from './src/assemblyTree.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';
import * as sheet from './src/toolPromptsSheet.js';
import { readSource } from './testSource.mjs';

const source = name => readSource(new URL(`./src/${name}`, import.meta.url), 'utf8');

// Audit AS-003 (2026-12-08): a joint's clicked face showed as Pick(...) text, its relation words were camelCase, and the typed axis stayed listed.
test('a frame joint pick reads as what was clicked, on which part', () => {
  for (const cls of ['Geometry.Joints.RevoluteJoint', 'Geometry.Assembly.MateSolid', 'Geometry.Joints.Constrain']) {
    assert.ok(framePickRow(cls, 'fromPoint'), cls);
    assert.ok(framePickRow(cls, 'toPoint'), cls);
  }
  assert.ok(!framePickRow('Geometry.Joints.MateFaces', 'fromPoint'), 'Face mate rows are pick-only rows already (a count)');
  assert.ok(!framePickRow('Geometry.Joints.RevoluteJoint', 'angle'));
  assert.equal(framePickText('"face"', 'cap1.solid'), 'Face of cap1');
  assert.equal(framePickText('"edge"', 'base'), 'Edge of base');
  assert.equal(framePickText('', 'cap1.solid'), 'Point on cap1');
  assert.equal(framePickText('"face"', ''), 'Face picked');
});
test('choice lists read in words and keep the MT value', () => {
  const choices = choicesFor({ type: 'String', domain: { options: ['coincident', 'pointOnPlane', 'lineOnPlane', 'parallel-x', 'normal:+z'] } });
  assert.deepEqual(choices.map(choice => choice.label), ['coincident', 'point on plane', 'line on plane', 'parallel-x', 'normal:+z']);
  assert.equal(choices[1].value, '"pointOnPlane"');
  assert.equal(optionWords('pinSlot'), 'pin slot');
});
test('the typed axis rows leave the form once their point is a clicked face or edge', () => {
  const picked = { fromPoint: 'Pick([0 m, 0 m, 0 m], [0, 0, 1])', fromEntity: '"face"', toPoint: '' };
  assert.ok(typedAxisUnused('Geometry.Joints.RevoluteJoint', 'fromNz', picked));
  assert.ok(!typedAxisUnused('Geometry.Joints.RevoluteJoint', 'toNz', picked), 'the other side is still typed');
  assert.ok(!typedAxisUnused('Geometry.Joints.RevoluteJoint', 'fromNz', { fromPoint: 'corner.point', fromEntity: '"point"' }));
  assert.ok(!typedAxisUnused('Geometry.Joints.RevoluteJoint', 'angle', picked));
  const form = source('ModuleForm.jsx');
  assert.match(form, /!typedAxisUnused\(module\.class, row\.name, values\)/);
  assert.match(form, />Re-pick</);
  assert.match(form, /!\(\(picks \|\| framePicked\(row\)\) && pickOnly\(row\)\) && control\(row\)/, 'a clicked frame has no Pick(...) text box');
});

// Audit AS-005 (2026-12-08): a component row had no Fix/Float or Isolate, and Open part only for a row that is itself a part.
test('a component row offers Fix or Float, Isolate and Open part', () => {
  const free = componentRowItems({ name: 'cap1', bindings: { solids: '[cap.solid]' } }, { bodyId: 'b7' });
  assert.equal(free[0].label, 'Fix in place');
  assert.deepEqual(free[0].run, { type: 'command', command: 'component.fix', params: { name: 'cap1', fixed: true } });   // round 3: one command for both kinds
  assert.equal(free[1].id, 'isolate');
  assert.equal(free[1].disabled, false);
  const fixed = componentRowItems({ name: 'base1', bindings: { grounded: 'true' } }, {});
  assert.equal(fixed[0].label, 'Float (free to move)');
  assert.equal(fixed[0].run.params.fixed, false);
  assert.equal(fixed[1].disabled, true, 'nothing of it shown: nothing to isolate');
  const modules = [{ name: 'cap', class: 'Bottle.Cap' }, { name: 'cap1', class: 'Geometry.Assembly.Component' }];
  assert.equal(componentPartModule({ bindings: { solids: '[cap.solid]' } }, modules).name, 'cap');
  assert.equal(componentPartModule({ bindings: { solids: '[]' } }, modules), null);
  const tree = source('BrowserTree.jsx');
  assert.match(tree, /componentRowItems\(menu\.module, \{ bodyId: componentBody\(menu\.module\)\?\.id, fixedParts: moduleTools\?\.document\?\.fixed,/);
  assert.match(tree, /openablePart\(menu\.module\) \? \[\{ id: 'openPart'/);
});

// Audit AS-005 round 3 (2026-12-09): Fix / Float and Isolate on a plain part module's row too, and Isolate keeps every body the part makes.
test('a plain part row has Fix or Float (the file keeps it fixed) and Isolate of all its bodies', () => {
  const cup = { name: 'cup', class: 'Bottle.Cup', bindings: {} };
  assert.equal(componentRowItems(cup, { bodyId: 'b1' })[0].label, 'Fix in place');
  const held = componentRowItems(cup, { bodyId: 'b1', fixedParts: ['cup'] });
  assert.equal(held[0].label, 'Float (free to move)');
  assert.deepEqual(held[0].run.params, { name: 'cup', fixed: false });
  assert.deepEqual(fixedParts('MT A {\n  descriptor { usage Template; fixed [\n      "cup", "lid"\n    ]; }\n  steps { }\n}'), ['cup', 'lid']);
  assert.deepEqual(fixedParts('MT A { descriptor { usage Template; } }'), []);
  const tree = source('BrowserTree.jsx');
  assert.match(tree, /menu\.module\.class === 'Geometry\.Assembly\.Component' \|\| assembly\?\.components\.some\(row => row\.module\.name === menu\.module\.name\) \? componentRowItems/, 'every part row, not only a Component');
  assert.match(tree, /ids: all\.map\(row => row\.id\)/, 'Isolate gets every body of the part');
  const view = source('ThreeWireframe.jsx');
  assert.match(view, /applyVisibility\('others',target\.ids\|\|target\.id\)/);
  assert.match(view, /const ids=Array\.isArray\(pointedId\)\?pointedId:/);
  assert.match(source('assemblyTree.js'), /fixedHere\.includes\(name\)/, 'the Browser\'s own reading shows it fixed too');
});

// Audit AS-006 (2026-12-08): the panel asks the server for the joint's own parameter on insert (tests/test_audit_as006_drive_parameter.py covers the edit).
test('inserting from a panel asks for a drive parameter', () => {
  assert.match(source('Ribbon.jsx'), /tools\.run\('module\.insert', \{ class: inserting\.class, name, bindings, \.\.\.options, driveParameter: true/);
});

// Audit SM-004 (2026-12-08): the sheet-metal panels had only the general row hints.
test('the sheet-metal panels have their own row hints and names', () => {
  for (const cls of ['BaseFlange', 'EdgeFlange', 'MiterFlange', 'Hem', 'Jog', 'CornerRelief', 'BreakCorner', 'CornerTrim', 'ContourFlange', 'FlangedCutout', 'FlatPattern', 'Unfold', 'Refold'])
    assert.ok(sheet.PROMPTS[cls], cls);
  for (const port of ['lengthFrom', 'position', 'relief', 'startInset', 'corner', 'setBack'])
    assert.ok(toolPromptFor('Geometry.SheetMetal.EdgeFlange', port).length > 20, port);
  assert.match(toolPromptFor('Geometry.SheetMetal.EdgeFlange', 'at'), /^Click/);
  assert.match(toolPromptFor('Geometry.SheetMetal.Hem', 'style'), /teardrop/);
  assert.equal(toolLabelFor('Geometry.SheetMetal.EdgeFlange', 'lengthFrom'), 'Length measured from');
  assert.equal(toolLabelFor('Geometry.SheetMetal.BaseFlange', 'kFactor'), 'K-factor');
});
test('every sheet hint names an input its class has', () => {
  const library = new URL('../model_library/Standard Library/Geometry/12SheetMetal/', import.meta.url);
  for (const [cls, rows] of [...Object.entries(sheet.PROMPTS), ...Object.entries(sheet.LABELS)]) {
    const text = readSource(new URL(`${cls}.mt`, library), 'utf8');
    for (const port of Object.keys(rows)) assert.match(text, new RegExp(`parameter \\S+ ${port}\\b`), `${cls}.${port}`);
  }
});

// Audit AS-020 round 3 (2026-12-09): the panels ask the server to write a pick on a moving parent on that parent (toFrame "parent");
// tests/test_audit_r3_as020_frame_picks.py checks what the server writes.
test('the insert and edit panels send framePicks with the file path', () => {
  const ribbon = source('Ribbon.jsx'), tree = source('BrowserTree.jsx');
  assert.match(ribbon, /tools\.run\('module\.insert', \{ class: inserting\.class, name, bindings, \.\.\.options, driveParameter: true, framePicks: tools\.path \|\| ''/);
  assert.match(ribbon, /tools\.preview\('module\.insert', \{ class: inserting\.class, name, bindings, \.\.\.options, framePicks: tools\.path \|\| ''/);
  assert.match(tree, /panelTools\.run\('module\.edit', \{ name: editing\.name, bindings, (\.\.\.editClassParam\(editing\), )?framePicks: viewKey \|\| ''/);
  assert.match(tree, /panelTools\.preview\('module\.edit', \{ name: editing\.name, bindings, (\.\.\.editClassParam\(editing\), )?framePicks: viewKey \|\| ''/);
});
