// Hands-on HS-13 and HS-14 (2026-12-08): Rip's edge is clicked (it guessed Path = Z axis and the preview failed), and every point row of clicks reads
// as a count with Remove last and Clear while open, not as raw [Pick(0.12, ...)] text (Break corner's Corners, Vent's Centre on sheet).
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { prefillBindings } from './src/commandMap.js';
import { framePickRow, pickLabelFor, pickOnlyFor, pickPromptFor, pickSnapFor, pickArrowFor } from './src/moduleCommands.js';
import { groupsFor } from './src/panelGroups.js';
import { loosePickText, openPickKind } from './src/pickRows.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';

const SM = name => `Geometry.SheetMetal.${name}`;
const ONE = 'Pick(0.12, 0.03, 0.0015, 0, 0, 1)', LIST = `[${ONE}, Pick(0.02, 0.03, 0.0015, 0, 0, 1)]`;

// Hands-on HS-13 (2026-12-08)
test('Rip: the edge to rip is a click on an edge, the first step, with no guessed axis', () => {
  assert.equal(pickOnlyFor(SM('Rip'), 'at'), 'edge');
  assert.equal(pickSnapFor(SM('Rip'), 'at'), null);              // the click stays where it is on the edge (it names the edge, not a corner)
  assert.equal(toolLabelFor(SM('Rip'), 'at'), 'Edges to rip');
  assert.match(toolPromptFor(SM('Rip'), 'at'), /^Click the corner edge to rip/);
  // the path Line is optional now: nothing guesses it (it took Origin.Z), and it waits folded under its own title
  const inputs = [{ name: 'sheet', type: 'Solid', required: true }, { name: 'at', type: 'List<Point>', required: false, default: '[]' },
    { name: 'path', type: 'Line', required: false }, { name: 'width', type: 'Length', required: false, default: '0.0005 m' }];
  const values = prefillBindings({ class: SM('Rip'), inputs }, [{ text: 'Origin.Z', type: 'Line' }, { text: 'base.solid', type: 'Solid', from: SM('BaseFlange') }]);
  assert.equal(values.path, undefined);
  assert.equal(values.sheet, 'base.solid');
  assert.deepEqual(groupsFor(SM('Rip'), inputs).map(group => [group.id, group.rows.map(row => row.name)]), [['rip-line', ['path']]]);
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/12SheetMetal/Rip.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter List<Point> at default \[\];/);
  assert.match(mt, /parameter Line path optional;/);
  assert.match(mt, /parameter Length width domain \[0\.00001 m,0\.1 m\] default 0\.0005 m;/);   // the width default is unchanged
});

// Hands-on HS-14 (2026-12-08)
test('Break corner and Corner relief pick corners, Corner trim a point on the flat pattern', () => {
  for (const name of ['BreakCorner', 'CornerRelief']) {
    assert.equal(pickOnlyFor(SM(name), 'at'), 'vertex', name);
    assert.equal(pickSnapFor(SM(name), 'at'), 'vertex', name);
    assert.equal(pickLabelFor(SM(name), 'at'), 'Corners', name);
    assert.equal(openPickKind(SM(name), { name: 'at', type: 'List<Point>' }, LIST), 'vertex', name);
  }
  assert.equal(pickOnlyFor(SM('CornerTrim'), 'at'), 'face');
  assert.equal(pickSnapFor(SM('CornerTrim'), 'at'), null);      // the relief goes where it is clicked
  assert.equal(toolLabelFor(SM('CornerTrim'), 'at'), 'Trim points');
});

test('the sheet forms are placed by a click on the face, Tab and the flanges by a click on the edge', () => {
  for (const name of ['Vent', 'Louver', 'Slot', 'Dimple', 'Lance', 'Bridge', 'CrossBreak', 'DishedHole', 'FlangedHole', 'FormingDie', 'FormingTool', 'FormingToolCatalogue', 'SheetGusset']) {
    assert.equal(pickOnlyFor(SM(name), 'at'), 'face', name);
    assert.equal(openPickKind(SM(name), { name: 'at', type: 'Point' }, ONE), 'face', name);   // the open row: "Placed on the face picked" and Clear
  }
  for (const name of ['Tab', 'EdgeFlange', 'Hem', 'MiterFlange', 'Jog', 'ContourFlange', 'SweptFlange', 'PathFlange']) assert.equal(pickOnlyFor(SM(name), 'at'), 'edge', name);
  assert.equal(pickArrowFor(SM('Jog'), 'at'), 'flange');
  assert.equal(pickPromptFor('face', 'at', 'Point'), 'Click a face in the 3D view to place it. Another click moves it there.');
});

test('a point row of clicks that names no one kind reads as a count while open; typed text keeps its box', () => {
  const box = 'Geometry.Solids.Box', corner = { name: 'corner', type: 'Point' };
  assert.equal(openPickKind(box, corner, ONE), 'point');
  assert.equal(openPickKind(box, corner, 'Origin.O'), null);           // a named point: the text box stays
  assert.equal(openPickKind(box, corner, ''), null);                   // cleared: the box is back, to type a point
  assert.equal(openPickKind(box, corner, `${ONE} + 1`), null);
  assert.equal(openPickKind(box, { name: 'sizeX', type: 'Length' }, ONE), null);
  assert.equal(openPickKind(SM('Vent'), { name: 'outline', type: 'List<Point>' }, LIST), 'point');
  assert.equal(loosePickText('Point', 1), 'Placed where you clicked');
  assert.equal(loosePickText('List<Point>', 2), '2 points picked');
  assert.equal(loosePickText('List<Point>', 1), '1 point picked');
  // a joint's clicked frame keeps its own summary ("Face of cap1")
  assert.ok(framePickRow('Geometry.Assembly.RigidJoint', 'fromPoint'));
  assert.equal(openPickKind('Geometry.Assembly.RigidJoint', { name: 'fromPoint', type: 'Point' }, ONE), null);
});

// Guard for the class of bug: every Point or List<Point> input of every Standard Library class shows a summary, not Pick text, once it holds
// only clicks (the frame picks of joints and mates have their own), and the panel's open row uses that rule.
function mtFiles(dir) {
  return readdirSync(dir).flatMap(name => { const path = join(dir, name); return statSync(path).isDirectory() ? mtFiles(path) : name.endsWith('.mt') ? [path] : []; });
}
test('guard: no point row of any library class shows raw Pick text while open', () => {
  const root = new URL('../model_library/Standard Library/', import.meta.url);
  const missing = [];
  let rows = 0;
  for (const file of mtFiles(fileURLToPath(root))) {
    const text = readFileSync(file, 'utf8'), name = /^\s*MT\s+(\w+)/m.exec(text)?.[1];
    if (!name) continue;
    for (const found of text.matchAll(/parameter\s+(List<Point>|Point)\s+(\w+)/g)) {
      const row = { name: found[2], type: found[1] }, value = row.type === 'Point' ? ONE : LIST;
      rows += 1;
      if (!openPickKind(name, row, value) && !framePickRow(name, row.name)) missing.push(`${name}.${row.name}`);
    }
  }
  assert.ok(rows > 50, `read ${rows} point rows`);
  assert.deepEqual(missing, []);
  // every sheet-metal `at` names what to click, but the parts that stand on a point of their own (no sheet to click) and Wall bend (an edge clicked
  // on the face the wall stands toward: neither an edge nor a face pick alone says both)
  const loose = [];
  for (const file of mtFiles(fileURLToPath(new URL('12SheetMetal/', new URL('Geometry/', root))))) {
    const text = readFileSync(file, 'utf8'), name = /^\s*MT\s+(\w+)/m.exec(text)?.[1];
    if (/parameter\s+(List<Point>|Point)\s+at\b/.test(text) && !pickOnlyFor(name, 'at')) loose.push(name);
  }
  assert.deepEqual(loose.sort(), ['ConicalBend', 'Hopper', 'RolledWall', 'WallBend']);
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const stepBody = row => \{\s*const picks = openPickKind\(module\.class, row, values\[row\.name\]\)/);
  assert.match(form, /if \(kind === 'point'\) return loosePickText\(row\.type, n\);/);
});
