import assert from 'node:assert/strict';
import test from 'node:test';
import { dimensionLabel, dimensionText, evalDimension } from './src/sketch/sketchModel.js';
import { halfText } from './src/sketch/sketchDimKinds.js';
import { dimensionHints } from './src/sketch/sketchExprHint.js';

// Audit SK-001 (2026-12-08): a bare number inside an expression was metres, so `10 + 5` solved as 15 m while the hint said 15 mm.
// The box, its hint, the solver and the MT text now read a sketch dimension by one rule: the feature panel's (expressionHints.js).
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-12, `${a} vs ${b}`);
const parameters = [{ name: 'h', type: 'Length', default: '40 mm' }, { name: 'n', type: 'Integer', default: '4' }, { name: 'w', default: '30' }];

test('bare numbers that are added or subtracted are millimetres', () => {
  near(evalDimension('10 + 5'), 0.015);
  near(evalDimension('10 mm + 5'), 0.015);
  near(evalDimension('20 - 5'), 0.015);
  near(evalDimension('inputs.h / 2 + 3', parameters), 0.023);
  near(evalDimension('w = 10 + 5'), 0.015);
});

test('bare numbers that multiply or divide stay plain factors', () => {
  near(evalDimension('inputs.h / 2', parameters), 0.02);
  near(evalDimension('2 * inputs.h', parameters), 0.08);
  near(evalDimension('inputs.n * 10 mm', parameters), 0.04);
  near(evalDimension('inputs.w', parameters), 0.03);          // an untyped bare default is millimetres, as before
  assert.ok(Number.isNaN(evalDimension('2 * 3')), 'no length in it');
});

test('a bare parameter name is not read (MT wants inputs.)', () => {
  assert.ok(Number.isNaN(evalDimension('h', parameters)));
  near(evalDimension('pi * 10 mm'), Math.PI * 0.01);
});

test('the MT text gets the same units the solver used', () => {
  assert.equal(dimensionText('10 + 5'), '10 mm + 5 mm');
  assert.equal(dimensionText('10 mm + 5'), '10 mm + 5 mm');
  assert.equal(dimensionText('inputs.h / 2'), 'inputs.h / 2');
  assert.equal(dimensionText('w = 40'), 'w = 40 mm');
  assert.equal(halfText('10 + 5'), '(10 mm + 5 mm)/2');
  near(evalDimension(halfText('10 + 5')), 0.0075);
});

test('the hint, the label and the solver agree', () => {
  for (const text of ['10 + 5', '10 mm + 5', 'inputs.h / 2 + 3']) {
    const hint = dimensionHints(text, 'Length', parameters)?.shown?.value;
    const mm = Number((evalDimension(text, parameters) * 1000).toFixed(6));
    assert.equal(hint, `= ${mm} mm`, text);
    assert.equal(dimensionLabel(text, parameters), `${mm} mm`);
  }
});
