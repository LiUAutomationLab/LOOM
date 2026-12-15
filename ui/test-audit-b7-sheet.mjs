// Design tools audit batch 7 (2026-12-08): sheet metal and weldments, the UI side.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { COMMAND_TABS, contextTabs } from './src/commandMap.js';
import { PROMPTS, LABELS } from './src/toolPromptsSheet.js';
import { groupsFor } from './src/panelGroups.js';
import { sheetRowWords } from './src/sheetRowWords.js';

const tab = id => COMMAND_TABS.find(item => item.id === id);
const classesOf = id => tab(id).panels.flatMap(panel => [...panel.commands, ...(panel.more || [])]).map(command => command.class).filter(Boolean);
const library = path => readFileSync(new URL(`../model_library/Standard Library/Geometry/${path}`, import.meta.url), 'utf8');

// Audit SM-016 (2026-12-08): the Sheet tab came forward for 19 hand-listed classes only; Convert to sheet sat on two tabs.
test('any sheet-metal or weldment class brings its tab, and a suppressed one does not', () => {
  for (const cls of ['CornerRelief', 'SheetGusset', 'WallBend', 'CornerTrim', 'TabAndSlot', 'Stamp', 'SweptFlange'])
    assert.deepEqual(contextTabs([{ class: `Geometry.SheetMetal.${cls}` }]), ['sheetmetal'], cls);
  for (const cls of ['CustomStructuralMember', 'BentTube', 'WeldAtContact', 'TrimExtendMember'])
    assert.deepEqual(contextTabs([{ class: `Geometry.Weldments.${cls}` }]), ['weldments'], cls);
  assert.deepEqual(contextTabs([{ class: 'Geometry.SheetMetal.Stamp', suppressed: true }]), []);
  assert.deepEqual(contextTabs([{ class: 'Geometry.SheetMetalish.Thing' }]), [], 'a package is matched up to its dot');
  assert.deepEqual(contextTabs([{ class: 'Geometry.Solids.RectBeam' }]), ['weldments'], 'whole class names still work');
});

test('Convert to sheet metal is one button, on the Sheet tab', () => {
  const places = COMMAND_TABS.filter(item => classesOf(item.id).includes('Geometry.SheetMetal.ConvertToSheet')).map(item => item.id);
  assert.deepEqual(places, ['sheetmetal']);
});

// Audit SM-023 (2026-12-08): the paired Tab and slot was on the Solid tab only; the Sheet tab's Hole wanted typed x, y, z.
test('the Sheet tab has Tab and slot, and holes only by the Hole wizard', () => {
  const sheet = classesOf('sheetmetal');
  assert.ok(sheet.includes('Geometry.SheetMetal.TabAndSlot'));
  assert.ok(!sheet.includes('Geometry.Operations.HoleSolid'));
  assert.ok(sheet.includes('Geometry.Hardware.HoleWizard'));
  assert.ok(!classesOf('model').includes('Geometry.SheetMetal.TabAndSlot'), 'one button per job');
});

// Audit SM-008, SM-017, SM-018 (2026-12-08): the new Edge flange rows have words and wait folded in their groups.
test('per-edge lengths, up to vertex, own K-factor and relief ratio have hints and fold away', () => {
  for (const name of ['lengths', 'upTo', 'kFactor', 'reliefRatio']) {
    assert.ok(PROMPTS.EdgeFlange[name], `EdgeFlange ${name} hint`);
    assert.ok(LABELS.EdgeFlange[name], `EdgeFlange ${name} label`);
    assert.match(library('12SheetMetal/EdgeFlange.mt'), new RegExp(`parameter \\S+ ${name} [^;]*optional;`), `${name} is optional`);
  }
  for (const cls of ['Hem', 'Jog', 'MiterFlange']) assert.ok(PROMPTS[cls].kFactor, cls);
  assert.match(PROMPTS.EdgeFlange.relief, /obround/);
  const rows = ['lengths', 'upTo', 'kFactor', 'bendTable', 'reliefRatio', 'relief'].map(name => ({ name, type: 'Real' }));
  const groups = Object.fromEntries(groupsFor('Geometry.SheetMetal.EdgeFlange', rows).map(group => [group.title, group.rows.map(row => row.name)]));
  assert.deepEqual(groups['Length per edge'], ['lengths', 'upTo']);
  assert.deepEqual(groups['Bend allowance'], ['kFactor', 'bendTable']);
  assert.ok(groups.Relief.includes('reliefRatio'));
  // a Base flange's K-factor stays a row of its own: it is the part's
  const base = groupsFor('Geometry.SheetMetal.BaseFlange', [{ name: 'kFactor', type: 'Real' }, { name: 'bendTable', type: 'String' }]);
  assert.deepEqual(base.map(group => group.title), ['Bend table']);
});

// Audit SM-024 (2026-12-08): Convert to sheet metal's thickness was inferred and never said.
test('Convert to sheet metal says an empty thickness is measured from the solid', () => {
  assert.equal(sheetRowWords('Geometry.SheetMetal.ConvertToSheet', 'thickness', {}, { inputs: ['solid', 'thickness'] }), 'empty: measured from the solid');
  assert.match(PROMPTS.ConvertToSheet.thickness, /measures/);
  assert.match(library('12SheetMetal/ConvertToSheet.mt'), /parameter Length thickness [^;]*optional;/);
});

// Audit SM-007 (2026-12-08): a gauge rule lists the radii its tools bend; a flange's empty bend radius row names them.
test('a flange on a gauge-rule sheet names the rule radii in its bend radius row', () => {
  const source = 'module Geometry.SheetMetal.BaseFlange plate; plate.rule = "Mild steel 16 ga"; module Geometry.SheetMetal.EdgeFlange wing; wing.sheet = plate.solid;';
  const rules = { 'Mild steel 16 ga': { thickness: 1.519, bendRadius: 1.6, kFactor: 0.44, gauge: '16 ga', radii: [1.6, 3.2] }, 'Mild steel 2.0 mm': { thickness: 2, bendRadius: 2, kFactor: 0.44 } };
  const words = sheetRowWords('Geometry.SheetMetal.EdgeFlange', 'bendRadius', { sheet: 'plate.solid' }, { inputs: ['sheet', 'bendRadius'], source, rules });
  assert.match(words, /the sheet's: 0\.0016 m \(the rule's tools: 1\.6, 3\.2 mm\)/);
  const plain = sheetRowWords('Geometry.SheetMetal.EdgeFlange', 'bendRadius', { sheet: 'plate.solid' }, { inputs: ['sheet', 'bendRadius'], source: source.replace('16 ga', '2.0 mm'), rules });
  assert.doesNotMatch(plain, /tools/);
  const pack = JSON.parse(readFileSync(new URL('../model_library/Standard Library/Specs/sheet_rules.json', import.meta.url), 'utf8'));
  assert.deepEqual(pack['Mild steel 16 ga'].radii, [1.6, 3.2]);
  assert.equal(pack['Mild steel 16 ga'].gauge, '16 ga');
});

// Audit SM-019 (2026-12-08): a hem turns over, sits by position and mitres at corners; a jog takes an angle.
test('Hem has flip, position and a miter gap; Jog an angle and position, each with words', () => {
  const hem = library('12SheetMetal/Hem.mt'), jog = library('12SheetMetal/Jog.mt');
  assert.match(hem, /parameter Boolean flip default false;/);
  assert.match(hem, /parameter String position domain \["bend outside", "material inside", "material outside"\] default "bend outside";/);
  assert.match(hem, /parameter Length cornerGap [^;]*optional;/);
  assert.match(jog, /parameter Angle angle domain \[1 deg,90 deg\] default 90 deg;/);
  for (const name of ['flip', 'position', 'cornerGap']) assert.ok(PROMPTS.Hem[name], `Hem ${name}`);
  for (const name of ['angle', 'position']) assert.ok(PROMPTS.Jog[name], `Jog ${name}`);
  const hemGroups = groupsFor('Geometry.SheetMetal.Hem', ['flip', 'position', 'cornerGap'].map(name => ({ name, type: 'String', default: '""' }))).map(group => group.title);
  assert.deepEqual(hemGroups, ['Corners', 'Position']);
});

// Audit SM-020 (2026-12-08): obround and constant-width corner reliefs, all corners at once; Rip on a flange edge.
test('Corner relief offers obround, constant width and All corners; Rip says it takes flange edges', () => {
  const relief = library('12SheetMetal/CornerRelief.mt');
  assert.match(relief, /domain \["rectangular", "round", "tear", "obround", "constant width"\] default "rectangular"/);
  assert.match(relief, /parameter Boolean allCorners default false;/);
  assert.match(relief, /parameter List<Point> at default \[\];/);
  assert.match(PROMPTS.CornerRelief.shape, /obround/);
  assert.equal(LABELS.CornerRelief.allCorners, 'All corners');
  assert.match(PROMPTS.Rip.at, /flat flange/);
  assert.match(library('12SheetMetal/Rip.mt'), /edge of a flat flange is ripped/);
});

// Audit SM-011 (2026-12-08): Path flange needed typed corner points; an open sketch now feeds it.
test('Path flange takes an open sketch as its path, and the Base flange tip points there', () => {
  const mt = library('12SheetMetal/PathFlange.mt');
  assert.match(mt, /parameter Curve path optional;/);
  assert.match(mt, /parameter List<Point> points default \[\];/);
  assert.match(PROMPTS.PathFlange.path, /open sketch/);
  const tip = cls => COMMAND_TABS.flatMap(item => item.panels).flatMap(panel => panel.commands).find(command => command.class === cls)?.tip;
  assert.match(tip('Geometry.SheetMetal.PathFlange'), /open sketch/);
  assert.match(tip('Geometry.SheetMetal.BaseFlange'), /open sketch: Path flange/);
});

// Audit WD-003 (2026-12-08): Trim/extend took a plane only.
test('Trim/extend takes a body as well as a plane', async () => {
  const { TOOL_PROMPTS, TOOL_LABELS } = await import('./src/toolPrompts.js');
  const mt = library('13Weldments/TrimExtendMember.mt');
  assert.match(mt, /parameter Plane plane optional;/);
  assert.match(mt, /parameter Solid body optional;/);
  assert.match(TOOL_PROMPTS.TrimExtendMember.body, /click the body to run the end to/);
  assert.equal(TOOL_LABELS.TrimExtendMember.body, 'Up to body');
});

// Audit SM-015 (2026-12-08): Sheet check drawn on the part opens the analysis panel's sheet-check kind.
test('SM-015: the 3D sheet check is an Inspect kind with a ribbon button', async () => {
  const { analysisKindOf, KIND_LABEL } = await import('./src/analysisPanelModel.js');
  assert.equal(analysisKindOf('inspect:sheet-check'), 'sheet-check');
  assert.equal(KIND_LABEL['sheet-check'], 'Sheet check');
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(map, /action: 'inspect:sheet-check'/);
});

// Audit WD-001 (2026-12-08): the per-corner list has a hint on both member tools.
test('WD-001: the corners row explains corner order and the empty entry', async () => {
  const { PROMPTS: weld } = await import('./src/toolPromptsWeld.js');
  for (const name of ['StructuralMember', 'CustomStructuralMember']) assert.match(weld[name].corners, /path order/);
});

// Audit WD-002 (2026-12-08): groove and plug welds are on the Weldments tab, with their own icons and hints.
test('WD-002: Groove weld and Plug weld buttons, icons and hints', async () => {
  const { iconFor, hasOwnIcon } = await import('./src/moduleIcons.js');
  const { PROMPTS: weld } = await import('./src/toolPromptsWeld.js');
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  for (const name of ['GrooveWeld', 'PlugWeld']) {
    assert.match(map, new RegExp(`class: 'Geometry\.Weldments\.${name}'`));
    assert.ok(hasOwnIcon(`Geometry.Weldments.${name}`), name);
    assert.ok(iconFor(`Geometry.Weldments.${name}`));
  }
  assert.match(weld.GrooveWeld.angle, /square groove/);
  assert.match(weld.PlugWeld.depth, /thickness/);
});

// Audit SM-010 (2026-12-08): swept flange along straight edges too, with start and end offsets.
test('SM-010: swept flange offsets have hints and the tip says straight edges work', () => {
  assert.match(PROMPTS.SweptFlange.startOffset, /short of the start/);
  assert.match(PROMPTS.SweptFlange.endOffset, /short of the end/);
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(map, /SweptFlange', tip: 'Run a sketched profile[^']*curved or straight/);
});

// Audit SM-014 (2026-12-08): one Export flat pattern dialog; its options become the export query the five buttons used.
test('SM-014: the flat export dialog request matches the old buttons and adds form marks', async () => {
  const { flatExportRequest } = await import('./src/flatExportModel.js');
  assert.deepEqual(flatExportRequest({}), { action: 'export:dxf', options: {} });      // the plain DXF, as Export DXF
  assert.deepEqual(flatExportRequest({ notes: true, layers: 'single', splines: 'arcs', labels: 'etch', forms: true }),
    { action: 'export:dxf', options: { dxfnotes: '1', dxflayers: 'single', dxfsplines: 'arcs', dxflabels: 'etch', dxfforms: '1' } });
  assert.equal(flatExportRequest({ split: true }).action, 'export:dxfparts');
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(map, /action: 'sheet:flat-export'/);
  const dialogs = readFileSync(new URL('./src/p6/P6Dialogs.jsx', import.meta.url), 'utf8');
  assert.match(dialogs, /'sheet:flat-export'\) return <FlatExportDialog/);
});

// Audit SM-022 (2026-12-08): Stamp placed at points, with an insertion point and a turn.
test('SM-022: stamp placement rows have hints', () => {
  assert.match(PROMPTS.Stamp.at, /one form each/);
  assert.match(PROMPTS.Stamp.insertionPoint, /middle of the punch/);
  assert.ok(PROMPTS.Stamp.rotation);
});

// Audit SM-014 round 3 (2026-12-09): the dialog is the one Sheet entry; the five option buttons beside it are gone.
test('SM-014: Sheet > Flat has only the Export flat pattern entry for the DXF', async () => {
  const { COMMAND_TABS } = await import('./src/commandMap.js');
  const sheet = COMMAND_TABS.find(tab => tab.id === 'sheetmetal');
  const dxf = sheet.panels.flatMap(panel => panel.commands).filter(command => /^export:dxf|^sheet:flat-export$/.test(command.action || ''));
  assert.deepEqual(dxf.map(command => command.action), ['sheet:flat-export']);
});

// Audit SM-024 round 3 (2026-12-09): the measured thickness is shown live in the Convert panel, read by the server as the convert reads it.
test('SM-024: Convert to sheet metal shows the thickness it measured', async () => {
  const { measuredReference } = await import('./src/sheetMeasure.js');
  const cls = 'Geometry.SheetMetal.ConvertToSheet', inputs = ['solid', 'thickness'];
  assert.equal(measuredReference(cls, { solid: 'plate.solid' }), 'plate.solid');
  assert.equal(measuredReference(cls, {}), null);
  assert.equal(measuredReference('Geometry.SheetMetal.EdgeFlange', { solid: 'plate.solid' }), null);
  assert.equal(sheetRowWords(cls, 'thickness', {}, { inputs, measured: { thickness: 0.0015 } }), 'empty: measured 0.0015 m');
  assert.equal(sheetRowWords(cls, 'thickness', {}, { inputs, measured: { thickness: 0.0015 }, shown: () => '1.5 mm' }), 'empty: measured 1.5 mm');
  assert.equal(sheetRowWords(cls, 'thickness', {}, { inputs, measured: { why: 'too thick' } }), 'empty: this solid does not read as sheet metal');
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /useSheetMeasure\(module\.class, values, currentSource, sourcePath\)/);
  assert.match(form, /measured: sheetMeasured/);
  const server = readFileSync(new URL('../mtstudio/studio/studio_server.py', import.meta.url), 'utf8');
  assert.match(server, /route == '\/api\/library\/sheet-measure'/);
});

// Audit SM-001 round 3 (2026-12-09): bend tables may be Excel files and an example ships; the rows say so.
test('SM-001: the bend table rows name the Excel files and the shipped example', () => {
  for (const cls of ['BaseFlange', 'EdgeFlange', 'MiterFlange', 'Hem', 'Jog']) {
    assert.match(PROMPTS[cls].bendTable, /\.xlsx, \.xls/, cls);
    assert.match(PROMPTS[cls].bendTable, /Mild steel DIN 6935 example/, cls);
  }
  readFileSync(new URL('../model_library/Standard Library/Specs/bend_tables/Mild steel DIN 6935 example.csv', import.meta.url), 'utf8');
});

// Audit SM-005 round 3 (2026-12-09): Flat pattern takes a fixed face and a grain direction (optional point lists, clicked in the 3D view).
test('SM-005: Flat pattern has Fixed face and Grain direction rows', () => {
  const mt = library('12SheetMetal/FlatPattern.mt');
  assert.match(mt, /parameter List<Point> fixed default \[\];/);
  assert.match(mt, /parameter List<Point> grain default \[\];/);
  assert.equal(LABELS.FlatPattern.fixed, 'Fixed face');
  assert.equal(LABELS.FlatPattern.grain, 'Grain direction');
  assert.match(PROMPTS.FlatPattern.grain, /straight edge/);
  assert.match(PROMPTS.FlatPattern.fixed, /stays put/);
});

// Audit SM-019 round 3 (2026-12-09): a jog at a sketch line and a double hem.
test('SM-019: Jog takes a sketch line and Hem a double style', () => {
  const jog = library('12SheetMetal/Jog.mt'), hem = library('12SheetMetal/Hem.mt');
  assert.match(jog, /parameter List<Point> at default \[\];/);
  assert.match(jog, /parameter Line path optional;/);
  assert.match(jog, /parameter Point hold optional;/);
  assert.match(hem, /domain \["open", "closed", "teardrop", "rolled", "double"\] default "open"/);
  assert.equal(LABELS.Jog.path, 'Sketch line to jog at');
  assert.match(PROMPTS.Jog.hold, /stays flat/);
  assert.match(PROMPTS.Hem.style, /double folds the return back/);
});

// Audit SM-010 round 3 (2026-12-09): Contour flange along a chain of edges, with start and end offsets.
test('SM-010: Contour flange runs round a chain of edges', () => {
  const mt = library('12SheetMetal/ContourFlange.mt');
  assert.match(mt, /parameter Length startOffset domain \[0 m,10 m\] optional;/);
  assert.match(mt, /parameter Length endOffset domain \[0 m,10 m\] optional;/);
  assert.match(PROMPTS.ContourFlange.at, /chain, mitred/);
  const map = readFileSync(new URL('./src/commandMap.js', import.meta.url), 'utf8');
  assert.match(map, /ContourFlange', tip: '[^']*round a chain, mitred/);
});

// Audit SM-022 round 3 (2026-12-09): a forming tool's stopping face, faces to remove, and Tab / arrow keys while placing.
test('SM-022: Stamp has a stopping face, faces to remove and flip; Tab and the arrows change it while placing', async () => {
  const { placementKey, turnsWhilePlacing } = await import('./src/formPlacementKeys.js');
  const mt = library('12SheetMetal/Stamp.mt');
  assert.match(mt, /parameter Point stopAt optional;/);
  assert.match(mt, /parameter List<Point> remove default \[\];/);
  assert.match(mt, /parameter Boolean flip default false;/);
  assert.equal(LABELS.Stamp.stopAt, 'Stopping face');
  const stamp = 'Geometry.SheetMetal.Stamp';
  assert.deepEqual(placementKey(stamp, 'at', 'Tab', { values: {} }), { field: 'flip', value: 'true' });
  assert.deepEqual(placementKey(stamp, 'at', 'Tab', { values: { flip: 'true' } }), { field: 'flip', value: 'false' });
  assert.deepEqual(placementKey(stamp, 'at', 'ArrowLeft', { values: { rotation: '0 deg' } }), { field: 'rotation', value: '90 deg' });
  assert.deepEqual(placementKey(stamp, 'at', 'ArrowRight', { values: { rotation: '90 deg' } }), { field: 'rotation', value: '0 deg' });
  assert.deepEqual(placementKey(stamp, 'at', 'ArrowLeft', { shift: true, values: { rotation: '' } }), { field: 'rotation', value: '15 deg' });
  assert.deepEqual(placementKey(stamp, 'at', 'ArrowLeft', { values: { rotation: '270 deg' } }), { field: 'rotation', value: '0 deg' });
  assert.equal(placementKey(stamp, 'at', 'ArrowLeft', { values: { rotation: 'turn * 2' } }), null);      // an expression is left alone
  assert.equal(placementKey(stamp, 'rotation', 'Tab', {}), null);                                        // only while the At row takes clicks
  assert.equal(placementKey(stamp, 'at', 'Tab', { typing: true }), null);                                // a text box keeps its keys
  assert.equal(placementKey('Geometry.SheetMetal.FormingToolCatalogue', 'at', 'Tab', {}), null);          // no flip there; Tab moves on
  assert.deepEqual(placementKey('Geometry.SheetMetal.FormingToolCatalogue', 'at', 'ArrowRight', { values: {} }), { field: 'rotation', value: '-90 deg' });
  assert.equal(turnsWhilePlacing('Geometry.SheetMetal.EdgeFlange'), false);
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /placementKey\(module\.class, active, event\.key/);
});

// Audit SM-003 round 3 (2026-12-09): the flange length handle is an arrow along the built flange, from where its flat starts, dragged in 3D.
test('SM-003: a flange length handle runs along the flange the trace says was built', async () => {
  const { flangeHandleFrom } = await import('./src/flangeHandle.js');
  const { valueHandleFor } = await import('./src/moduleCommands.js');
  const close = (a, b) => a.forEach((value, i) => assert.ok(Math.abs(value - b[i]) < 1e-9, `${a} vs ${b}`));
  // the 100 x 60 x 2 mm plate's right edge flanged up: the bend starts at x = 100 mm on the top face, its flat 20 mm long
  const up = { start: [0.1, 0, 0.002], d: [0, 1, 0], o: [1, 0, 0], n: [0, 0, 1], radius: 0.002, angle: Math.PI / 2, width: 0.06, length: 0.02, thickness: 0.002 };
  const trace = [{ instance_path: 'm.plate', class: 'BaseFlange', outputs: { solid: { sheet: { bends: [] } } } },
    { instance_path: 'm.wing', class: 'EdgeFlange', inputs: { sheet: { sheet: { bends: [] } } }, outputs: { solid: { sheet: { bends: [up] } } } }];
  const aim = flangeHandleFrom(trace, 'wing', 'Geometry.SheetMetal.EdgeFlange', 'length');
  close(aim.anchor, [0.102, 0.03, 0.004]);      // the inside end of the bend, mid-width: 20 mm along it is the flange's tip
  close(aim.direction, [0, 0, 1]);              // up the flange
  close(flangeHandleFrom(trace, '', 'Geometry.SheetMetal.EdgeFlange', 'length').anchor, aim.anchor);   // inserting: the last flange of the class
  assert.equal(flangeHandleFrom(trace, 'other', 'Geometry.SheetMetal.EdgeFlange', 'length'), null);   // not built: the ring stays
  // a hem's return runs back over the sheet
  const hem = { ...up, angle: Math.PI, radius: 0.00025 };
  const hemmed = [{ instance_path: 'm.edge', class: 'Hem', inputs: { sheet: { sheet: { bends: [] } } }, outputs: { solid: { sheet: { bends: [hem] } } } }];
  close(flangeHandleFrom(hemmed, 'edge', 'Hem', 'length').direction, [-1, 0, 0]);
  // a jog: height on its first bend, length on its second
  const second = { ...up, start: [0.104, 0, 0.014], o: [0, 0, 1], n: [-1, 0, 0] };
  const jogged = [{ instance_path: 'm.step', class: 'Jog', inputs: { sheet: { sheet: { bends: [] } } }, outputs: { solid: { sheet: { bends: [up, second] } } } }];
  close(flangeHandleFrom(jogged, 'step', 'Jog', 'height').direction, [0, 0, 1]);
  close(flangeHandleFrom(jogged, 'step', 'Jog', 'length').direction, [-1, 0, 0]);      // the second bend's own normal (it was picked on the outer face)
  for (const cls of ['EdgeFlange', 'MiterFlange', 'Hem']) assert.equal(valueHandleFor(`Geometry.SheetMetal.${cls}`).along, 'flange');
  assert.equal(valueHandleFor('Geometry.SheetMetal.Jog', 'height').along, 'flange');
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const sizeAnchor = flangeAim \? flangeAim\.anchor :/);
  assert.match(form, /const sizeNormal = flangeAim \? flangeAim\.direction :/);
});
