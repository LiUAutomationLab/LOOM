import assert from 'node:assert/strict';
import test from 'node:test';
import { indexSource } from './src/mtSymbols.js';
import { applyEdits, closest, collectProblems, countProblems, distance, fixesFor } from './src/mtProblems.js';

const box = { class: 'Geometry.Solids.Box', name: 'Box', summary: '', inputs: [{ name: 'width', type: 'Length', required: true, kind: 'value' }, { name: 'height', type: 'Length', required: true, kind: 'value' }, { name: 'depth', type: 'Length', required: false, default: '5 mm', kind: 'value' }], outputs: [] };
const classes = new Map([[box.class, box]]);
const wrap = body => `MT Demo {\n  descriptor { usage Template; }\n  steps {\n${body}\n  }\n}`;
const problems = (text, extra = {}) => collectProblems({ text, index: indexSource(text), classes, ...extra });

test('distance and closest find the name that was meant', () => {
  assert.equal(distance('width', 'widht'), 2);
  assert.deepEqual(closest('widht', ['width', 'height', 'depth']), ['width']);
  assert.deepEqual(closest('zzz', ['width', 'height']), []);
});

test('an unknown name is a warning with a Change-to fix for the nearest declared name', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = 10 mm;\n    plate.height = 20 mm;\n    let thick = 3 mm;\n    plate.depth = thik;');
  const list = problems(text), hit = list.find(item => item.kind === 'unknown-name');
  assert.ok(hit, 'found');
  assert.equal(hit.severity, 'warning');
  const fix = hit.fixes.find(item => item.id === 'rename:thick');
  assert.ok(fix);
  assert.ok(applyEdits(text, fix.edits).includes('plate.depth = thick;'));
});

test('an unknown class offers the right short name', () => {
  const text = wrap('    module Geometry.Solids.Boxx plate;');
  const hit = problems(text).find(item => item.kind === 'unknown-class');
  assert.ok(hit);
  assert.ok(hit.fixes.some(item => item.label === 'Change to Geometry.Solids.Box'));
  assert.ok(applyEdits(text, hit.fixes[0].edits).includes('module Geometry.Solids.Box plate;'));
});

test('a missing required input is added with a placeholder under the module line', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = 10 mm;');
  const hit = problems(text).find(item => item.kind === 'missing-input');
  assert.ok(hit);
  assert.deepEqual(hit.missing, ['height']);
  const fixed = applyEdits(text, hit.fixes[0].edits);
  assert.match(fixed, /module Geometry\.Solids\.Box plate;\n {4}plate\.height = 10 mm;\n {4}plate\.width/);
  assert.equal(problems(fixed).filter(item => item.kind === 'missing-input').length, 0);
});

test('an input that the class does not have is changed to the closest one', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = 10 mm;\n    plate.height = 1 mm;\n    plate.dept = 2 mm;');
  const hit = problems(text).find(item => item.kind === 'unknown-input');
  assert.ok(hit);
  assert.equal(hit.owner, 'plate');
  assert.ok(applyEdits(text, hit.fixes[0].edits).includes('plate.depth = 2 mm;'));
});

test('a duplicate declaration is renamed to a free name', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    module Geometry.Solids.Box plate;');
  const hit = problems(text).find(item => item.kind === 'duplicate');
  assert.ok(hit);
  assert.ok(applyEdits(text, hit.fixes[0].edits).includes('Box plate_2;'));
});

test('the MT error is an error at its line; a failed build is an error on its module with suppress, roll-back and helper fixes', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = 10 mm;\n    plate.height = 20 mm;');
  const syntax = problems(text, { validationError: 'MT syntax error at line 4, column 3: unexpected }' });
  assert.equal(syntax[0].severity, 'error'); assert.equal(syntax[0].source, 'syntax'); assert.equal(syntax[0].line, 4);
  const modules = [{ name: 'plate', class: box.class, bindings: {} }];
  const built = problems(text, { modules, sourcePath: 'p/Demo.mt', evaluation: { warnings: ['Build error: plate: Box width must be positive'], module_states: { plate: 'failed' }, wireframe: null } });
  const row = built.find(item => item.source === 'build');
  assert.ok(row, 'build row'); assert.equal(row.severity, 'error'); assert.equal(row.module, 'plate');
  assert.deepEqual(row.fixes.map(item => item.id), ['suppress', 'rollback', 'ask-helper']);
  assert.deepEqual(countProblems(built), { errors: built.filter(p => p.severity === 'error').length, warnings: built.filter(p => p.severity === 'warning').length, infos: built.filter(p => p.severity !== 'error' && p.severity !== 'warning').length });
});

test('errors come before warnings, and hints only when asked for', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = 10 mm;\n    plate.height = 20 mm;\n    let spare = 3 mm;\n    plate.depth = nope;');
  const list = problems(text, { validationError: 'line 2: boom' });
  assert.equal(list[0].severity, 'error');
  assert.ok(!list.some(item => item.source === 'efficiency'));
  const withHints = problems(text, { hints: true });
  assert.ok(withHints.some(item => item.source === 'efficiency' && item.severity === 'hint'));
  assert.equal(withHints.at(-1).severity, 'hint');
});

test('the MT message about a class it could not find is not listed twice', () => {
  const text = wrap('    module Geometry.Solids.Boxx plate;');
  const list = problems(text, { validationError: 'Unavailable or ambiguous method class Geometry.Solids.Boxx' });
  assert.equal(list.filter(item => item.source === 'syntax').length, 0);
  assert.equal(list.filter(item => item.kind === 'unknown-class').length, 1);
  const other = problems(text, { validationError: 'Something else is wrong' });
  assert.equal(other.filter(item => item.source === 'syntax').length, 1);
});

test('a build warning that no other row says is added, with its line and module', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = inputs.nope;\n    plate.height = 20 mm;');
  const list = problems(text, { sourcePath: 'p/Demo.mt', warnings: ['Unresolved inputs: p/Demo.mt:5: Unknown MT symbol nope', 'Wing: spar is thinner than the skin'] });
  const failed = list.find(item => item.source === 'build' && /Unknown MT symbol/.test(item.message));
  assert.ok(failed); assert.equal(failed.severity, 'error'); assert.equal(failed.line, 5); assert.equal(failed.module, 'plate');
  assert.equal(failed.message.includes('Demo.mt'), false);
  assert.ok(list.some(item => item.severity === 'warning' && /thinner than the skin/.test(item.message)));
  const again = problems(text, { sourcePath: 'p/Demo.mt', warnings: ['Unresolved inputs: p/Demo.mt:5: Unknown MT symbol nope', 'Unresolved inputs: p/Demo.mt:5: Unknown MT symbol nope'] });
  assert.equal(again.filter(item => /Unknown MT symbol/.test(item.message)).length, 1);
});

test("the evaluator's own 'Did you mean' becomes a fix on that line", () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = inputs.tableLenth - 2 mm;\n    plate.height = 20 mm;');
  const list = problems(text, { sourcePath: 'p/Demo.mt', warnings: ["Unresolved inputs: p/Demo.mt:5: There is no declared field or input named 'tableLenth'. Did you mean 'tableLength'? It has: tableLength"] });
  const row = list.find(item => item.source === 'build');
  const fix = row.fixes.find(item => item.id === 'mean:tableLength');
  assert.ok(fix); assert.equal(fix.label, 'Change tableLenth to tableLength');
  assert.ok(applyEdits(text, fix.edits).includes('plate.width = inputs.tableLength - 2 mm;'));
});

test('a mistyped parameter is changed to inputs.name', () => {
  const lines = ['MT Demo {', '  descriptor { usage Template; }', '  parameters { parameter Length width default 1 m; }', '  steps {', '    module Geometry.Solids.Box plate;', '    plate.width = widht;', '    plate.height = 20 mm;', '  }', '}'];
  const text = lines.join('\n');
  const hit = problems(text).find(item => item.kind === 'unknown-name');
  assert.ok(hit);
  const fix = hit.fixes.find(item => item.id === 'rename:width');
  assert.equal(fix.label, 'Change to inputs.width');
  assert.ok(applyEdits(text, fix.edits).includes('plate.width = inputs.width;'));
});

test('a class opened on its own, with no inputs, is a note and not an error', () => {
  const text = wrap('    module Geometry.Solids.Box plate;\n    plate.width = inputs.w;\n    plate.height = 20 mm;');
  const list = problems(text, { sourcePath: 'p/Demo.mt', warnings: ['Unresolved inputs: make_output.solid: unresolved value input (required binding)'] });
  const row = list.find(item => item.source === 'build');
  assert.ok(row); assert.equal(row.severity, 'info');
  assert.match(row.message, /^This block needs an input/);
  assert.equal(countProblems(list).errors, 0);
});

test('a sheet feature after the flat pattern: one click points the flat at it (SM-006 live check)', () => {
  const text = 'module tray = Geometry.SheetMetal.BaseFlange();\nmodule flat = Geometry.SheetMetal.FlatPattern();\n  flat.sheet = tray.solid;\nmodule slot_1 = Geometry.SheetMetal.Slot();\nslot_1.sheet = tray.solid;\n';
  const problem = { source: 'build', severity: 'warning', module: 'flat', message: 'flat: slot_1 comes after the flat pattern and is not in it: move Flat pattern to the end (set its sheet to slot_1.solid) so it unfolds it too' };
  const fix = fixesFor(problem, { index: indexSource(text), classes: new Map(), text }).find(item => item.id === 'flat-to-end');
  assert.ok(fix, 'offered');
  assert.equal(applyEdits(text, fix.edits), text.replace('flat.sheet = tray.solid', 'flat.sheet = slot_1.solid'));
});

test('the flat-pattern fix also reads the message as the Problems list shows it, without the module prefix', () => {
  const text = 'module flat = Geometry.SheetMetal.FlatPattern();\nflat.sheet = tray.solid;\n';
  const problem = { source: 'build', severity: 'warning', module: 'flat', message: 'slot_1 comes after the flat pattern and is not in it: move Flat pattern to the end (set its sheet to slot_1.solid) so it unfolds it too' };
  const fix = fixesFor(problem, { index: indexSource(text), classes: new Map(), text }).find(item => item.id === 'flat-to-end');
  assert.equal(applyEdits(text, fix.edits), text.replace('tray.solid', 'slot_1.solid'));
});

test('the flat-pattern fix finds the sheet line written after the module on the same line (SheetMetalTrayDemo)', () => {
  const text = '    module Geometry.SheetMetal.FlatPattern flat; flat.sheet = tray.solid;\n    module Geometry.SheetMetal.Slot slot_1;\n    slot_1.sheet = tray.solid;\n';
  const problem = { source: 'build', severity: 'warning', module: 'flat', message: 'slot_1 comes after the flat pattern and is not in it: move Flat pattern to the end (set its sheet to slot_1.solid) so it unfolds it too' };
  const fix = fixesFor(problem, { index: indexSource(text), classes: new Map(), text }).find(item => item.id === 'flat-to-end');
  assert.equal(applyEdits(text, fix.edits), text.replace('flat.sheet = tray.solid', 'flat.sheet = slot_1.solid'));
});

test('a file in the words of before 2026-12-14 is told once, at the first of them, with the fix', () => {
  const extrude = 'MT Demo {\n  descriptor { usage Template; }\n  naturalLanguage { summary "the algorithm { of configuration.x"; }\n  algorithm {\n    module Geometry.Solids.Extrude boss; boss.reverse = true; boss.height = configuration.h;\n  }\n}';
  const found = problems(extrude).filter(row => row.kind === 'old-words');
  assert.equal(found.length, 1);
  assert.equal(found[0].line, 3); assert.equal(found[0].severity, 'warning');
  assert.equal(extrude.slice(found[0].from, found[0].to), 'naturalLanguage');
  assert.equal(found[0].message, 'Older words: naturalLanguage is now about, algorithm is now steps, reverse is now flip, configuration is now parameters (4 places). The file still works.');
  assert.deepEqual(found[0].fixes.map(fix => [fix.label, fix.command]), [['Use the new words', 'file.new_words']]);
});

test('the new words, an input of one\'s own called reverse and a part called algorithm are no old words', () => {
  assert.deepEqual(problems(wrap('    module Geometry.Solids.Box top; top.width = steps.a.b; module My.Own gear; gear.reverse = true; box.algorithm.x = 1;')).filter(row => row.kind === 'old-words'), []);
});
