// Tool guide audit, partly-fixed rows (2026-12-09): TG-037 Tee directions by a list or a click; TG-073/TG-184 Flange and Bent bracket stand on a
// clicked face and are sheet-metal parts; TG-242 Split face takes a flat face for its plane; TG-246 Trim keeps the side clicked; TG-193 Angle plane
// opens at 45 deg; TG-209 Extrude two sides opens (and stays) mid-plane until side 2 is set; TG-114/TG-141 Port's tips say what it is for. The
// kernel side is tests/test_tool_guide_partly_p4.py. Run: node --test test-tool-guide-partly-p4.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { clickRowRole, lengthTriplesFor } from './src/clickPlacement.js';
import { readWay, wayValues, wayChoices } from './src/lengthDirection.js';
import { constructionPickFor, constructionStep, copiedPick, CONSTRUCTION_BODIES, oneOfMissing } from './src/constructionInputs.js';
import { pickLimitFor, pickOnlyFor, pickKeepsDirection } from './src/moduleCommands.js';
import { toolPromptFor, toolLabelFor } from './src/toolPrompts.js';
import { groupsFor } from './src/panelGroups.js';
import { followedRows, insertLengths, insertStarts } from './src/modelScale.js';
import { COMMAND_TABS } from './src/commandMap.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const lib = path => read(`../model_library/Standard Library/Geometry/${path}`);
const commands = COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands.map(command => ({ ...command, tab: tab.id }))));
const tipOf = (tab, label) => commands.find(command => command.tab === tab && command.label === label)?.tip || '';
const goodTip = tip => { assert.ok(tip.length >= 60, tip); assert.match(tip, /^(Click|Choose)\b/, tip); assert.match(tip, /you get/i, tip); };

test('TG-037 Tee: header and branch are a Direction list with a click on an edge or face, written as a unit vector', () => {
  const cls = 'Geometry.Pipes.PipeTee', triples = lengthTriplesFor(cls);
  assert.deepEqual(triples.map(triple => triple.fields), [['headerDx', 'headerDy', 'headerDz'], ['branchDx', 'branchDy', 'branchDz']]);
  assert.ok(triples.every(triple => triple.way && !triple.distance), 'a way only: no distance row, no drag arrow');
  for (const name of ['headerDx', 'headerDy', 'headerDz', 'branchDx', 'branchDy', 'branchDz']) assert.equal(clickRowRole(cls, name), 'more', name);
  const fields = triples[0].fields, defaults = { headerDx: '1', headerDy: '0', headerDz: '0' };
  assert.equal(readWay(fields, {}, defaults).key, '+x');                          // the class default reads as +X
  assert.equal(readWay(fields, { headerDx: '0', headerDz: '-1' }, defaults).key, '-z');
  assert.equal(readWay(fields, { headerDx: 'a' }, defaults).key, 'custom');      // an expression stays typed (Custom)
  assert.deepEqual(wayValues(fields, [0, 3, 4]), { headerDx: '0', headerDy: '0.6', headerDz: '0.8' });   // plain numbers, not lengths
  assert.deepEqual(wayValues(fields, [0, 0, 0]), {});
  const choices = wayChoices(readWay(fields, { headerDy: '0.6', headerDx: '0', headerDz: '0.8' }, defaults));
  assert.ok(choices.some(choice => choice.key === 'edge' && /edge or out of a face/.test(choice.label)));
  assert.ok(choices.some(choice => choice.key === 'vector'));
  // the click takes edges and faces (not only edges), and the rows skip the distance and the move arrow
  const rows = read('./src/PlacementRows.jsx');
  assert.match(rows, /triple\.way \? \{ active: true \} : \{ active: true, only: 'edge' \}/);
  assert.match(rows, /!custom && !triple\.way && <div/);
  assert.match(rows, /triples\[focus\] && !triples\[focus\]\.way/);
  const tip = tipOf('pipes', 'Tee');
  goodTip(tip);
  assert.match(tip, /Header along/); assert.match(tip, /Branch toward/);
});

test('TG-073 / TG-184 Flange and Bent bracket: a face click stands it on the face and also places the corner', () => {
  const cls = 'Geometry.SheetMetal.SheetMetalFlange';
  assert.equal(constructionPickFor(cls, 'at'), 'face');
  assert.equal(pickOnlyFor(cls, 'at'), 'face');
  assert.ok(pickKeepsDirection(cls, 'at'));                                       // the face normal goes with the click
  assert.equal(pickLimitFor(cls, 'at'), 1);
  assert.equal(CONSTRUCTION_BODIES.SheetMetalFlange.at, 'onSolid');
  assert.equal(constructionStep(cls, 'at'), true);
  assert.equal(constructionStep(cls, 'onSolid'), false);
  assert.deepEqual(copiedPick(cls, 'at', '[Pick(10 mm, 0 mm, 5 mm, 0, 0, 1)]', {}), { origin: 'Pick(10 mm, 0 mm, 5 mm, 0, 0, 1)' });
  assert.deepEqual(copiedPick(cls, 'at', '[Pick(10 mm, 0 mm, 5 mm, 0, 0, 1)]', { origin: 'Origin.O' }), {});   // a corner set on its own stays
  assert.match(toolPromptFor(cls, 'at'), /^Optional: click a face/);
  assert.equal(toolLabelFor(cls, 'at'), 'Face to stand on');
  const text = lib('12SheetMetal/SheetMetalFlange.mt'), rows = [...text.matchAll(/parameter (\S+) (\w+)/g)].map(([, type, name]) => ({ name, type }));
  assert.deepEqual(groupsFor('SheetMetalFlange', rows).map(group => group.title), ['Sheet rules']);   // rule and K-factor folded
  assert.match(text, /parameter Length bendRadius domain \[0\.00005 m,0\.5 m\] default 0\.002 m;/);  // class defaults unchanged
  for (const [tab, label] of [['model', 'Sheet flange'], ['sheetmetal', 'Bent bracket']]) {
    const tip = commands.find(command => command.class === cls && command.label === label)?.tip || '';
    goodTip(tip);
    assert.match(tip, /face/); assert.ok(tab);
  }
  assert.match(commands.find(command => command.label === 'Bent bracket').tip, /sheet-metal part: Edge flange, Hem and Flat pattern work on it/);
});

test('TG-242 Split face: a flat face click (and an offset) stands for the plane', () => {
  const cls = 'Geometry.Operations.SplitFace';
  assert.equal(constructionPickFor(cls, 'planeAt'), 'face');
  assert.equal(pickLimitFor(cls, 'planeAt'), 1);
  assert.equal(constructionStep(cls, 'planeAt'), true);
  assert.equal(constructionStep(cls, 'planeSolid'), false);
  assert.match(oneOfMissing(cls, 'planeAt', {}), /click a flat face/);
  assert.equal(oneOfMissing(cls, 'plane', { planeAt: '[Pick(0 mm, 1 mm, 2 mm, -1, 0, 0)]' }), null);
  assert.match(toolPromptFor(cls, 'planeAt'), /^Click a flat face/);
  assert.match(lib('07Operations/SplitFace.mt'), /parameter Plane plane optional;/);
  const tip = commands.find(command => command.class === cls)?.tip || '';
  goodTip(tip); assert.match(tip, /flat face whose plane cuts them/);
});

test('TG-246 Trim: a click on the part decides the side to keep', () => {
  const cls = 'Geometry.Operations.TrimByPlane';
  assert.equal(constructionPickFor(cls, 'keepAt'), 'face');
  assert.equal(pickLimitFor(cls, 'keepAt'), 1);
  assert.equal(constructionStep(cls, 'keepAt'), true);
  assert.equal(constructionStep(cls, 'keep'), false);                              // the word waits under More
  assert.match(toolPromptFor(cls, 'keepAt'), /^Click the part on the side to keep/);
  assert.match(lib('07Operations/TrimByPlane.mt'), /parameter String keep domain \["above", "below"\] default "above";/);
  const tip = commands.find(command => command.class === cls)?.tip || '';
  goodTip(tip); assert.match(tip, /click the part on the side to keep/);
});

test('TG-193 Angle plane opens at 45 deg; its class default stays 30 deg', () => {
  assert.deepEqual(insertStarts('Geometry.Planes.AnglePlane'), { angle: '45 deg' });
  assert.deepEqual(insertStarts('Geometry.Planes.OffsetPlane'), {});
  assert.match(lib('03Planes/AnglePlane.mt'), /parameter Angle angle domain \[-180 deg,180 deg\] default 30 deg;/);
  assert.match(toolPromptFor('Geometry.Planes.AnglePlane', 'angle'), /45 deg \(the start value\)/);
  assert.match(read('./src/ModuleForm.jsx'), /Object\.entries\(insertStarts\(module\.class\)\)/);
});

test('TG-209 Extrude two sides opens mid-plane: side 2 starts equal to side 1 and follows it until set', () => {
  const sizes = insertLengths('Geometry.Solids.ExtrudeTwoSides', [{ name: 'distance', metres: 0.01 }, { name: 'distance2', metres: 0.005 }], 0.2);
  assert.equal(sizes.distance, sizes.distance2);
  const small = insertLengths('Geometry.Solids.ExtrudeTwoSides', [{ name: 'distance', metres: 0.01 }, { name: 'distance2', metres: 0.005 }], 0.004);
  assert.equal(small.distance, small.distance2);                                // shrunk together on a small model
  assert.match(lib('06Solids/ExtrudeTwoSides.mt'), /parameter Length distance2 domain \[0 m,1000 m\] default 5 mm;/);
  const cls = 'Geometry.Solids.ExtrudeTwoSides', start = { distance: '10 mm', distance2: '10 mm' };
  assert.deepEqual(followedRows(cls, 'distance', '30 mm', start), { distance2: '30 mm' });
  assert.deepEqual(followedRows(cls, 'distance', '30 mm', start, new Set(['distance2'])), {});           // opened by the user: its own now
  assert.deepEqual(followedRows(cls, 'distance', '30 mm', { distance: '10 mm', distance2: '4 mm' }), {});   // set apart already
  assert.deepEqual(followedRows('Geometry.Solids.Extrude', 'distance', '30 mm', start), {});
  assert.match(read('./src/ModuleForm.jsx'), /followedRows\(module\.class, row\.name, text, previous, looked\.current\)/);
  assert.match(toolPromptFor(cls, 'distance2'), /starts equal to side 1/);
});

test('TG-114 / TG-141 Port stays on both ribbons, and its tips say what it is for and how it differs from Port on part and Port in', () => {
  for (const tab of ['pipes', 'cables']) {
    const ports = commands.filter(command => command.tab === tab && command.class === 'Geometry.Pipes.Port');
    assert.equal(ports.length, 1, `${tab}: one Port`);
    assert.equal(commands.filter(command => command.tab === tab && command.label === 'Port').length, 1, `${tab}: no other button called Port`);
    const tip = ports[0].tip;
    goodTip(tip);
    assert.match(tip, /loose connection point/);
    assert.match(tip, /Port on part gives the part a named port that moves with it/);
    assert.ok(commands.some(command => command.tab === tab && command.class === 'Geometry.Pipes.PortAt'), `${tab} has Port on part`);
  }
  assert.match(tipOf('pipes', 'Port'), /Port in reads that port back/);
});
