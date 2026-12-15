// Sketch relations: icons, the readable Relations list, and the conflict card's repairs (design tools audit, batch 3, 2026-12-08).
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { RELATIONS, contextItems } from './src/sketch/sketchMenus.js';
import { EXTRA_RELATIONS } from './src/sketch/sketchDimKinds.js';
import { readSketch, rulesOf, writeItem } from './src/sketch/sketchModel.js';
import { constraintRows } from './src/sketch/sketchTools.js';
import { RELATION_ICONS, chipParts, chipWidth, hasRelationIcon } from './src/sketch/sketchRelationIcons.js';
import { filterRelations, readableStatement, relationRows, sameStatement, statementKey } from './src/sketch/sketchRelationList.js';
import { repairChoices, tryRepairs } from './src/sketch/sketchRepair.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const sketch = (lines, dims = [], angles = []) => readSketch(lines, dims, angles);
const BOX = ['point p1 0 0 fixed', 'point p2 0.04 0.001', 'point p3 0.04 0.02', 'line L1 p1 p2', 'line L2 p2 p3'];

// Audit SK-013 (2026-12-08)
test('SK-013: every relation the editor offers or marks has a drawn icon', () => {
  for (const row of [...RELATIONS, ...EXTRA_RELATIONS]) assert.ok(hasRelationIcon(row.name), `no icon for ${row.name}`);
  for (const name of ['fixcurve', 'online', 'centred', 'symmetric', 'midpoint']) assert.ok(hasRelationIcon(name), `no icon for the ${name} mark`);
  for (const [name, icon] of Object.entries(RELATION_ICONS)) assert.ok(icon.d || icon.dash || icon.dots?.length, `${name} draws nothing`);
});

test('SK-013: a small shape\'s chip shows each icon once with its count, and is wide enough for them', () => {
  const parts = chipParts([{ icon: 'tangent', mark: 'T' }, { icon: 'equal', mark: '=' }, { icon: 'tangent', mark: 'T' }, { icon: 'horizontal', mark: 'H' }]);
  assert.deepEqual(parts.map(part => [part.icon, part.n]), [['tangent', 2], ['equal', 1], ['horizontal', 1]]);
  assert.ok(chipWidth(parts) >= 3 * 12 + 6 + 8, 'three icons, one count, the gaps and the padding');
  assert.equal(chipWidth([]), 18);
});

test('SK-013: the menus, Properties and the context bar draw the same icons', () => {
  const model = sketch([...BOX, 'horizontal L1', 'perpendicular L1 L2']);
  assert.deepEqual(rulesOf(model, 'e', 'L1').map(row => row.relation), ['horizontal', 'perpendicular']);
  const items = contextItems({ target: { kind: 'edge', name: 'L1', t: 'line' }, edges: [{ name: 'L1', t: 'line', a: 'p1', b: 'p2' }], rules: rulesOf(model, 'e', 'L1') });
  const add = items.find(item => item.id === 'add-relation'), drop = items.find(item => item.id === 'relations');
  assert.ok(add.children.every(child => hasRelationIcon(child.relation)), 'Add relation rows carry their icon');
  assert.deepEqual(drop.children.map(child => child.relation), ['horizontal', 'perpendicular']);
  const editor = source('sketch/SketchEditor.jsx');
  assert.match(source('sketch/SketchContextBar.jsx'), /applyRelation\(name\)}><RelationIcon name={name}/, 'context bar: relation icons, not letters');      // moved out of the editor (audit SK-046)
  assert.match(editor, /<SceneMenu items={menu.items} onRun={runMenu} iconFor=/, 'right-click menu: relation icons');
  assert.match(editor, /icon: item\.t, title: `\$\{title\}: select and press Delete/, 'marks on the drawing carry their icon');
  assert.match(source('SceneMenu.jsx'), /iconFor\?\.\(child\)/);
  assert.match(source('sketch/SketchProperties.jsx'), /<RelationIcon name={rule.relation}/);
});

// Audit SK-015 (2026-12-08)
test('SK-015: the Relations list reads in words, with each row\'s status', () => {
  const model = sketch([...BOX, 'horizontal L1', 'dim dx p1 p2 #0', 'dim dy p1 p2 #1 at 0.01 0.02', 'vertical L9', 'ref distance p1 p3'], ['40 mm', '10 mm']);
  const solved = { solved: false, failed: ['dim dy p1 p2 #1 (without it the rest can be met)', 'horizontal L1 (without it the rest can be met)'], redundant: ['dim dx p1 p2 #0'] };
  const rows = relationRows(model, constraintRows(model, writeItem), solved);
  const by = text => rows.find(row => row.text.startsWith(text));
  assert.equal(by('Horizontal').text, 'Horizontal: L1');
  assert.equal(by('Horizontal').relation, 'horizontal');
  assert.equal(by('Vertical distance').text, 'Vertical distance: p1, p2 = 10 mm');
  assert.equal(by('Vertical distance').status, 'conflict', 'matched though the file has `at` and the solver its reason');
  assert.equal(by('Horizontal:').status, 'conflict');
  assert.equal(by('Horizontal distance').status, 'redundant');
  assert.equal(by('Vertical:').status, 'dangling', 'L9 is not in the sketch');
  assert.equal(by('Distance').text, 'Distance: p1, p3 (driven)');
  assert.equal(by('Distance').status, 'ok');
  assert.deepEqual(filterRelations(rows, 'dangling').map(row => row.text), ['Vertical: L9']);
  assert.equal(filterRelations(rows, 'over').length, 3);
  assert.deepEqual(filterRelations(rows, 'selected', ['L1']).map(row => row.text), ['Horizontal: L1']);
  assert.equal(filterRelations(rows, 'all').length, rows.length);
  const panel = source('sketch/SketchPanels.jsx');
  assert.match(panel, /RELATION_FILTERS\.map/, 'the filters are shown');
  assert.match(panel, /onPointerEnter={\(\) => onHover\?\.\(row\)}/, 'hovering a row lights what it holds');
  assert.match(source('sketch/SketchEditor.jsx'), /setRelationHover\(row \? row\.entities : null\)/);
});

test('SK-015/SK-016: solver statements read in words, the reason kept', () => {
  const model = sketch([...BOX, 'dim dy p1 p2 #0 at 0.01 0.02'], ['10 mm']);
  assert.equal(statementKey('dim dy p1 p2 #0 at 0.01 0.02'), 'dim dy p1 p2 #0');
  assert.ok(sameStatement('dim dy p1 p2 #0 at 0.01 0.02 ordinate', 'dim dy p1 p2 #0 (without it the rest can be met)'));
  assert.equal(readableStatement(model, 'dim dy p1 p2 #0 (without it the rest can be met)', writeItem), 'Vertical distance: p1, p2 = 10 mm (without it the rest can be met)');
  assert.equal(readableStatement(model, 'tangent X Y', writeItem), 'tangent X Y', 'no match: as it came');
  assert.match(source('sketch/SketchEditor.jsx'), /\$\{CONFLICT\} \$\{result\.failed\.slice\(0, 3\)\.map\(text => readableStatement\(/);
});

// Audit SK-016 (2026-12-08)
test('SK-016: the conflict card offers undo, driven and remove, and only those the solver can meet', async () => {
  const before = sketch([...BOX, 'horizontal L1', 'dim dx p1 p2 #0'], ['40 mm']);
  const model = sketch([...BOX, 'horizontal L1', 'dim dx p1 p2 #0', 'dim dy p1 p2 #1 at 0.01 0.02'], ['40 mm', '10 mm']);
  const choices = repairChoices(model, before, ['dim dy p1 p2 #1', 'horizontal L1'], { writeItem });
  assert.deepEqual(choices.map(choice => choice.kind), ['undo', 'driven', 'remove']);
  assert.equal(choices[1].label, 'Make driven: Vertical distance: p1, p2 = 10 mm');
  assert.equal(choices[2].label, 'Remove Horizontal: L1');
  const driven = choices[1].model.items.find(item => item.t === 'dim' && item.kind === 'dy');
  assert.ok(driven.driven, 'the dimension stays, driven');
  assert.deepEqual(driven.at, [0.01, 0.02], 'where its value is drawn is kept');
  assert.ok(!choices[2].model.items.some(item => item.t === 'horizontal'));
  assert.equal(repairChoices(model, null, ['dim dy p1 p2 #1'], { writeItem })[0].kind, 'driven', 'no undo with nothing to undo');
  // the stand-in solver: only a sketch without the horizontal rule solves; one choice throws
  const solve = async candidate => { if (candidate === choices[0].model) throw new Error('down'); return { solved: !candidate.items.some(item => item.t === 'horizontal'), samples: {} }; };
  const found = await tryRepairs(choices, solve);
  assert.deepEqual(found.map(choice => choice.kind), ['remove']);
  assert.ok(found[0].result.samples, 'the answer is kept for the preview');
  const editor = source('sketch/SketchEditor.jsx');
  assert.match(editor, /tryRepairs\(repairChoices\(current, previous, culprits/, 'the editor tries each before offering it');
  assert.match(editor, /onPointerEnter={\(\) => setRepairPreview\(choice\)}/, 'pointing at a choice previews it');
  assert.match(editor, /sk-repair-ghost/);
});

test('the conflict is said once: the red bar is left out while the card with the ways out is open', async () => {
  const { CONFLICT } = await import('./src/sketch/sketchRepair.js');
  assert.match(CONFLICT, /cannot all be met/);
  assert.ok(source('sketch/SketchEditor.jsx').includes('!(repair && !refOffer && !keep && problem.startsWith(CONFLICT))'));
});
