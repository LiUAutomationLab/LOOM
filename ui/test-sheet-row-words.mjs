// Hands-on HS-05, HS-06, HS-10 (2026-12-08): the rows of a sheet-metal panel say what the build uses, not the class default.
// Run: node --test test-sheet-row-words.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { HEM_GAP_DEFAULT, ruleOverrides, sheetRowWords, sheetSettings, sheetStart, withRule } from './src/sheetRowWords.js';
import { restateLength } from './src/moduleCommands.js';

const RULES = { 'Aluminium 1.5 mm': { thickness: 1.5, bendRadius: 1.5, kFactor: 0.4 }, 'Shop 2': { thickness: 2, bendRadius: 3, kFactor: 0.44, hemGap: 0.8 } };
const mm = text => restateLength(text, 'mm');
const BASE_INPUTS = ['profile', 'plane', 'thickness', 'bendRadius', 'kFactor', 'rule', 'bendMethod', 'bendValue', 'bendTable'];
const FLANGE_INPUTS = ['sheet', 'at', 'length', 'angle', 'bendRadius'];
const HEM_INPUTS = ['sheet', 'at', 'length', 'gap', 'style'];
const TRAY = readFileSync(new URL('../tests/fixtures/removed_models/User Library/CadTools/SheetMetalTrayDemo.mt', import.meta.url), 'utf8');
const withRuleSource = rule => `MT P { steps {
    module Geometry.SheetMetal.BaseFlange baseFlange;
    baseFlange.profile = sketch_1.profile;
    baseFlange.rule = "${rule}";
    baseFlange.thickness = 2 mm;
    module Geometry.SheetMetal.EdgeFlange edgeFlange;
    edgeFlange.sheet = baseFlange.solid;
} }`;

test('HS-10: with a Sheet rule chosen, Thickness, Bend radius and K-factor say the rule\'s values and are not taken from the row', () => {
  const values = { rule: '"Aluminium 1.5 mm"', thickness: '2 mm', bendRadius: '2 mm', kFactor: '0.44' };
  const words = row => sheetRowWords('Geometry.SheetMetal.BaseFlange', row, values, { inputs: BASE_INPUTS, rules: RULES, shown: mm });
  assert.equal(words('thickness'), 'from the rule: 1.5 mm');
  assert.equal(words('bendRadius'), 'from the rule: 1.5 mm');
  assert.equal(words('kFactor'), 'from the rule: 0.4');
  assert.equal(sheetRowWords('Geometry.SheetMetal.BaseFlange', 'thickness', values, { inputs: BASE_INPUTS }), 'from the rule');   // rules not loaded yet
  assert.equal(ruleOverrides('Geometry.SheetMetal.BaseFlange', 'thickness', values, BASE_INPUTS), true);
  assert.equal(ruleOverrides('Geometry.SheetMetal.BaseFlange', 'thickness', { thickness: '2 mm' }, BASE_INPUTS), false);   // no rule: the row is the user's
  assert.equal(sheetRowWords('Geometry.SheetMetal.BaseFlange', 'thickness', { rule: '""' }, { inputs: BASE_INPUTS }), null);
  // choosing the rule clears the 2 mm the insert wrote, so the MT does not keep a value the build ignores
  assert.deepEqual(withRule('Geometry.SheetMetal.BaseFlange', values), { rule: '"Aluminium 1.5 mm"', thickness: '', bendRadius: '', kFactor: '' });
  assert.deepEqual(withRule('Geometry.SheetMetal.BaseFlange', { rule: '', thickness: '2 mm' }), { rule: '', thickness: '2 mm' });
  // the same for the other classes that take a rule
  assert.equal(sheetRowWords('Geometry.SheetMetal.PathFlange', 'thickness', values, { inputs: ['thickness', 'rule'], rules: RULES, shown: mm }), 'from the rule: 1.5 mm');
});

test('HS-06: an empty Edge flange bend radius is the sheet\'s, followed back through the features to the base flange', () => {
  // the tray demo: walls.sheet = base.solid, base.bendRadius = inputs.bendRadius (default 0.002 m); tray (a HoleSolid) reads walls.solid
  assert.equal(sheetStart(TRAY, 'tray.solid').name, 'base');
  const flange = { sheet: 'tray.solid' };
  assert.equal(sheetRowWords('Geometry.SheetMetal.EdgeFlange', 'bendRadius', flange, { inputs: FLANGE_INPUTS, source: TRAY, shown: mm }), "the sheet's: 2 mm");
  // a rule on the base gives the rule's radius
  assert.equal(sheetRowWords('Geometry.SheetMetal.EdgeFlange', 'bendRadius', { sheet: 'edgeFlange.solid' }, { inputs: FLANGE_INPUTS, source: withRuleSource('Shop 2'), rules: RULES, shown: mm }), "the sheet's: 3 mm");
  // a base flange with nothing written: the class default
  const bare = 'module Geometry.SheetMetal.BaseFlange b; b.profile = s.profile; module Geometry.SheetMetal.Jog j; j.sheet = b.solid;';
  assert.equal(sheetSettings(bare, 'j.solid').bendRadius, 0.002);
  assert.equal(sheetRowWords('Geometry.SheetMetal.Jog', 'bendRadius', { sheet: 'b.solid' }, { inputs: FLANGE_INPUTS, source: bare, shown: mm }), "the sheet's: 2 mm");
  // not traced (no source): still says where the radius comes from
  assert.equal(sheetRowWords('Geometry.SheetMetal.EdgeFlange', 'bendRadius', { sheet: 'x.solid' }, { inputs: FLANGE_INPUTS }), "the sheet's bend radius");
  // the base flange's own bend radius keeps its class default words
  assert.equal(sheetRowWords('Geometry.SheetMetal.BaseFlange', 'bendRadius', {}, { inputs: BASE_INPUTS }), null);
  assert.equal(sheetRowWords('Geometry.Operations.FilletEdges', 'bendRadius', { sheet: 'x.solid' }, { inputs: ['sheet', 'bendRadius'] }), null);
});

test('HS-05: an empty Hem gap says what it means: the rule\'s hem gap, else 0.5 mm', () => {
  assert.equal(HEM_GAP_DEFAULT, 0.0005);
  assert.equal(sheetRowWords('Geometry.SheetMetal.Hem', 'gap', { sheet: 'walls.solid' }, { inputs: HEM_INPUTS, source: TRAY, shown: mm }), "empty: 0.5 mm (or the sheet rule's hem gap)");
  assert.equal(sheetRowWords('Geometry.SheetMetal.Hem', 'gap', { sheet: 'baseFlange.solid' }, { inputs: HEM_INPUTS, source: withRuleSource('Shop 2'), rules: RULES, shown: mm }), "empty: the rule's 0.8 mm");
});

test('the kernel and the library still say what these words promise', () => {
  const kernel = readFileSync(new URL('../mtstudio/kernel/geometry_sheet.py', import.meta.url), 'utf8');
  assert.match(kernel, /get\('hemGap', 0\.5\) \/ 1000/);                                    // HS-05: hem gap without a rule
  assert.match(kernel, /'bendRadius', nonnegative=True\) or sheet\['radius'\]/);            // HS-06: an empty radius is the sheet's
  assert.match(kernel, /raw = \{\*\*raw, 'thickness': thickness_mm \/ 1000, 'bendRadius': radius_mm \/ 1000, 'kFactor': k_value/);   // HS-10: the rule wins
  const base = readFileSync(new URL('../model_library/Standard Library/Geometry/12SheetMetal/BaseFlange.mt', import.meta.url), 'utf8');
  assert.match(base, /parameter Length thickness domain \[[^\]]+\] default 0\.002 m;/);
  assert.match(base, /parameter Length bendRadius domain \[[^\]]+\] default 0\.002 m;/);
});

test('the feature panel uses the words and keeps a rule-set row read-only', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /placeholder=\{[^}]*sheetWords\(row\) \?\?/);
  assert.match(form, /readOnly=\{ruleOverride\(row\)\}/);
  assert.match(form, /row\.name === 'rule' \? withRule\(module\.class/);
  assert.match(form, /return sheetWords\(row\) \?\? zeroWords\(module\.class, row, values\) \?\? defaultWords\(/);
});
