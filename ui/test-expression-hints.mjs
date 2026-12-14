import assert from 'node:assert/strict';
import test from 'node:test';
import { evaluateHint, suggestNext } from './src/expressionHints.js';

const parameters = [{ name: 'width', type: 'Length', default: '40 mm' }, { name: 'turns', type: 'Integer', default: '3' }, { name: 'tilt', type: 'Angle', default: '30 deg' }];

test('an expression shows what it works out to, in the document units', () => {
  assert.deepEqual(evaluateHint('inputs.width * 2', 'Length', parameters, 'mm'), { value: '= 80 mm' });
  assert.deepEqual(evaluateHint('width / 4 + 3', 'Length', parameters, 'mm'), { value: '= 13 mm' });
  assert.deepEqual(evaluateHint('10 + 5 mm', 'Length', parameters, 'mm'), { value: '= 15 mm' });   // a bare number reads in the document's units
  assert.deepEqual(evaluateHint('pi * 10 mm', 'Length', parameters, 'mm'), { value: '= 31.416 mm' });
  assert.deepEqual(evaluateHint('sqrt(16) * 1 mm', 'Length', parameters, 'mm'), { value: '= 4 mm' });
  assert.deepEqual(evaluateHint('sin(inputs.tilt)', 'Real', parameters, 'mm'), { value: '= 0.5' });
  assert.deepEqual(evaluateHint('inputs.tilt * 2', 'Angle', parameters, 'mm'), { value: '= 60 deg' });
  assert.deepEqual(evaluateHint('width * 2', 'Length', parameters, 'in'), { value: '= 3.1496 in' });
});

test('a plain literal gets no hint; a wrong expression says why', () => {
  assert.equal(evaluateHint('40 mm', 'Length', parameters, 'mm'), null);
  assert.equal(evaluateHint('12.5', 'Length', parameters, 'mm'), null);
  assert.equal(evaluateHint('', 'Length', parameters, 'mm'), null);
  assert.equal(evaluateHint('width * 2', 'String', parameters, 'mm'), null);
  assert.ok(evaluateHint('nothing * 2', 'Length', parameters, 'mm').error);
  assert.ok(evaluateHint('inputs.width * inputs.width', 'Length', parameters, 'mm').error);   // a length times a length is not a length
  assert.match(evaluateHint('inputs.tilt + 1', 'Length', parameters, 'mm').error, /angle|length|cannot/);
});

test('suggestions follow the word being typed: parameters of the right type, functions, constants, then units after a number', () => {
  assert.deepEqual(suggestNext('wi', 'Length', parameters).map(item => item.label), ['inputs.width']);
  assert.equal(suggestNext('wi', 'Length', parameters)[0].insert, 'inputs.width');
  assert.equal(suggestNext('2 * wi', 'Length', parameters)[0].insert, '2 * inputs.width');
  assert.ok(suggestNext('sq', 'Length', parameters).some(item => item.label === 'sqrt('));
  assert.ok(suggestNext('p', 'Length', parameters).some(item => item.label === 'pi'));
  assert.deepEqual(suggestNext('40', 'Length', parameters).map(item => item.label), ['mm', 'cm', 'm', 'in', 'ft']);
  assert.deepEqual(suggestNext('30', 'Angle', parameters).map(item => item.label), ['deg', 'rad']);
  assert.equal(suggestNext('40', 'Integer', parameters).length, 0);
  assert.equal(suggestNext('wi', 'String', parameters).length, 0);
  assert.ok(suggestNext('', 'Length', parameters).some(item => item.label === 'inputs.width'));
  assert.ok(suggestNext('', 'Angle', parameters).every(item => item.label !== 'inputs.width'));
});
