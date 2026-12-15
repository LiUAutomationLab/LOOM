// Audit X-004 (2026-12-08): MT and kernel words on screen said plainly, by one reader (plainWords.js); the raw MT stays in tooltips and the Code view.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync, readdirSync } from 'node:fs';
import { defaultWords, framePickText, moduleWords, optionWords, plainName, plainText, valueWords } from './src/plainWords.js';
import { choicesFor, framePickText as fromCommands, optionWords as optionFromCommands } from './src/moduleCommands.js';
import { valueWords as fromGuide, defaultWords as defaultFromGuide } from './src/featureGuide.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

test('X-004: names in words', () => {
  assert.equal(plainName('fromPoint'), 'From point');
  assert.equal(plainName('ExtrudeClosedProfile'), 'Extrude closed profile');
  assert.equal(plainName('sketch_1'), 'Sketch 1');
  assert.equal(plainName('spacing2'), 'Spacing 2');
  assert.equal(plainName('XY'), 'XY');
  assert.equal(moduleWords('topWood'), 'Top wood');
  assert.equal(optionWords('pointOnPlane'), 'point on plane');
  assert.equal(plainName('seedOnly'), 'Seed only');
});

test('X-004: values in words; numbers and expressions as typed', () => {
  assert.equal(valueWords('Pick(0.01, 0.02, 0.003)'), '1 point picked');
  assert.equal(valueWords('[Pick(0.01, 0.02, 0.003, 0, 0, 1), Pick(0.02, 0.02, 0.003, 0, 0, 1)]'), '2 points picked');
  assert.equal(valueWords('[]'), 'none');
  assert.equal(valueWords('"pointOnPlane"'), 'point on plane');
  assert.equal(valueWords('true'), 'yes');
  assert.equal(valueWords('sketch_1.profile'), 'Sketch 1 · profile');
  assert.equal(valueWords('Origin.XY'), 'XY plane');
  assert.equal(valueWords('inputs.wall'), 'inputs.wall');
  assert.equal(valueWords('10 mm + 2 mm'), '10 mm + 2 mm');
  assert.equal(defaultWords({ type: 'String', default: '"pointOnPlane"' }), 'default point on plane');
  assert.equal(defaultWords({ type: 'List<Solid>', default: '[]' }), 'none');
  assert.equal(defaultWords({ type: 'Length', default: '1 m' }, text => text.replace('1 m', '1000 mm')), 'default 1000 mm');
  assert.equal(framePickText('"face"', 'cup_1.solid'), 'Face of cup_1');
  assert.deepEqual(choicesFor({ type: 'Boolean' }).map(choice => [choice.value, choice.label]), [['true', 'yes'], ['false', 'no']]);   // the MT still says true
});

test('X-004: messages lose their Pick coordinates and camelCase input names', () => {
  assert.equal(plainText('mate_1: fromPoint = Pick(0.01, 0, 0.02) found no face'), 'mate_1: fromPoint = a picked point found no face');
  assert.equal(plainText('at = [Pick(1, 2, 3), Pick(4, 5, 6)] is outside the body'), 'at = 2 points picked is outside the body');
  assert.equal(plainText('Required inputs not set on mate_1: fromPoint, toPoint'), 'Required inputs not set on mate_1: from point, to point');
  assert.equal(plainText("Geometry.Joints.MateSolid has no input 'fromNormal'"), "Geometry.Joints.MateSolid has no input 'from normal'");
  assert.equal(plainText('a default [] list'), 'a default none list');
  assert.equal(plainText('Extrude failed: the profile is open'), 'Extrude failed: the profile is open');
});

test('X-004: one reader; the old homes hand on to it', () => {
  assert.equal(fromCommands, framePickText);
  assert.equal(optionFromCommands, optionWords);
  assert.equal(fromGuide, valueWords);
  assert.equal(defaultFromGuide, defaultWords);
});

test('X-004: every place that showed raw MT reads it through plainWords', () => {
  const form = source('ModuleForm.jsx');
  assert.match(form, /export const fieldLabel = plainName;/);   // the panel's row titles use the same reader
  assert.match(form, /<option value="">\{defaultWords\(row\) \|\| 'choose'\}<\/option>/);   // a drop-down's empty choice: default point on plane, not default pointOnPlane
  assert.match(form, /defaultWords\(\(info\.parameters \|\| \[\]\)\.find\(row => row\.name === controls\.direction\)\)/);
  assert.match(form, /<b title=\{item\.text\}>\{valueWords\(item\.text\)\}<\/b>/);   // the choice list: words, the MT in the tooltip
  assert.match(form, /title=\{`\$\{labelOf\(item\)\}: /);                            // the guide's chips: the row's own name, as on the row (GAP-016)
  assert.match(source('FeatureValues.jsx'), /<span>\{plainName\(row\.name\)\}<small>/);
  const tree = source('BrowserTree.jsx');
  assert.match(tree, /const classWords = cls => plainName\(shortClass\(cls\)\)/);
  assert.ok(!/<small>[^<]*shortClass\(/.test(tree), 'the Browser shows no bare class name');
  assert.ok(!/(row\.note|row\.label) \|\| shortClass\(/.test(tree));
  assert.match(source('ProblemsPanel.jsx'), /\{plainText\(item\.message\)\}/);
  assert.match(source('StudiesDialog.jsx'), /plainName\(shortClass\(row\.class\)\)/);
  // the class of the bug: no panel writes "default " + the raw MT default any more
  for (const name of readdirSync(new URL('./src/', import.meta.url)).filter(file => /\.jsx$/.test(file)))
    assert.ok(!/`default \$\{String\([^`]*default/.test(source(name)), `${name} shows a raw MT default`);
});
