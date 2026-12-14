import assert from 'node:assert/strict';
import test from 'node:test';
import { dimensionHints } from './src/sketch/sketchExprHint.js';

const parameters = [{ name: 'width', type: 'Length', default: '40 mm' }, { name: 'tilt', type: 'Angle', default: '30 deg' }];

test('the sketch dimension box evaluates an expression like the feature panel does', () => {
  assert.deepEqual(dimensionHints('inputs.width * 2', 'Length', parameters).shown, { value: '= 80 mm' });
  assert.deepEqual(dimensionHints('inputs.tilt * 2', 'Angle', parameters).shown, { value: '= 60 deg' });
  assert.ok(dimensionHints('nothing * 2', 'Length', parameters).shown.error);
  assert.equal(dimensionHints('', 'Length', parameters)?.shown ?? null, null);
});

test('it suggests parameters, functions and units, and keeps a "name =" prefix when one is inserted', () => {
  assert.deepEqual(dimensionHints('2 * wi', 'Length', parameters).next.map(item => item.insert), ['2 * inputs.width']);
  assert.equal(dimensionHints('gap = wi', 'Length', parameters).next[0].insert, 'gap = inputs.width');
  assert.deepEqual(dimensionHints('45', 'Angle', parameters).next.map(item => item.label), ['deg', 'rad']);
  assert.ok(dimensionHints('sq', 'Length', parameters).next.some(item => item.label === 'sqrt('));
  assert.equal(dimensionHints('gap = 12 mm', 'Length', parameters), null);   // a plain literal needs no hint
});
