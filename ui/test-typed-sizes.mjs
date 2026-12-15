// Typed sizes (audit DM-053 to DM-057): one reader for every value box.
import assert from 'node:assert/strict';
import test from 'node:test';
import { commaNote, degreesMinutes, typedSize } from './src/typedSizes.js';
import { addUnits, evaluateHint } from './src/expressionHints.js';
import { withUnit } from './src/moduleCommands.js';
import { angleShown, lengthShown, parseLength } from './src/format.js';
import { dimensionText, evalAngle, evalDimension } from './src/sketch/sketchModel.js';
import { handleExpression } from './src/handleExpression.js';

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`);

test('what people type, as MT reads it', () => {
  for (const [typed, read] of [['60,5', '60.5'], ['60,5 mm', '60.5 mm'], ['1 3/8 in', '1.375 in'], ['3/8"', '0.375 in'], ['1-3/8"', '1.375 in'], ["5'", '5 ft'], ['6"', '6 in'], ["5' 6\"", '66 in'], ["5'-6 1/2\"", '66.5 in'],
    ['5 ft 6 in', '66 in'], ['250 um', '0.25 mm'], ['12,5 µm', '0.0125 mm'], ['5 mil', '0.005 in'], ['2 yd', '6 ft'], ['3 inches', '3 in'], ["30° 15' 30\"", '30.2583333333 deg'], ['45°', '45 deg'], ['-60,5', '-60.5'],
    ['inputs.w + 1 3/8 in', 'inputs.w + 1.375 in'], ['10 + 2,5', '10 + 2.5']]) assert.equal(typedSize(typed), read, typed);
});
test('what is left alone', () => {
  for (const text of ['min(60,5)', 'max(10 mm,5 mm)', 'if kind == "M6" then 5 mm else 6 mm', 'inputs.w / 2', '40/2', '1,000', '5 ft - 6 in', 'w2 * 3', 'a / 3 in', '0.5 rad', 'if kind == "5,5" then 1 mm else 2 mm'])
    assert.equal(typedSize(text), text, text);
  assert.match(commaNote('1,000'), /1\.000 or 1000/);
  assert.equal(commaNote('60,5'), null);
  assert.equal(commaNote('max(1,200)'), null);
});
test('every box reads them the same', () => {
  near(evalDimension(dimensionText('60,5')), 0.0605);
  near(evalDimension(dimensionText('1 3/8 in')), 0.034925);
  near(evalDimension(dimensionText("5' 6\"")), 1.6764);
  near(evalDimension(dimensionText('3/8', 'in')), 0.009525);
  near(evalAngle("30° 30'") * 180 / Math.PI, 30.5);
  near(evalAngle('22,5') * 180 / Math.PI, 22.5);
  assert.equal(withUnit('60,5', 'Length', 'mm'), '60.5 mm');
  assert.equal(withUnit("5' 6\"", 'Length', 'mm'), '66 in');
  assert.equal(withUnit('22,5', 'Angle', 'mm'), '22.5 deg');
  assert.equal(withUnit('2,5', 'Real', 'mm'), '2.5');
  assert.equal(withUnit('60, 80', 'List<Length>', 'mm'), '60, 80');
  near(parseLength('60,5', { units: 'mm' }), 0.0605);
  near(parseLength("5' 6\"", { units: 'mm' }), 1.6764);
  assert.equal(addUnits('60,5', 'mm'), '60.5 mm');
  near(handleExpression('60,5 + 2', undefined, 'mm').value, 0.0625);
  assert.match(evaluateHint('1,000', 'Length', [], 'mm').error, /1\.000 or 1000/);
  assert.equal(evaluateHint('60,5', 'Length', [], 'mm').value, '= 60.5 mm');
});
test('feet with inches, and degrees with minutes, shown', () => {
  assert.equal(lengthShown(1.6764, { units: 'ft', decimals: 3, feetInches: true, fractions: 16 }), "5' 6\"");
  assert.equal(lengthShown(1.6891, { units: 'ft', decimals: 3, feetInches: true, fractions: 16 }), "5' 6 1/2\"");
  assert.equal(lengthShown(-0.0254, { units: 'ft', decimals: 3, feetInches: true }), '-1"');
  assert.equal(lengthShown(0.3047999, { units: 'ft', decimals: 2, feetInches: true }), "1' 0\"");
  assert.equal(lengthShown(1.6764, { units: 'ft', decimals: 3 }), '5.5 ft');
  assert.equal(degreesMinutes(30.2583333), "30° 15' 30\"");
  assert.equal(degreesMinutes(29.9999999), '30°');
  assert.equal(angleShown(30.5, { angles: 'dms', decimals: 2 }), "30° 30'");
});
