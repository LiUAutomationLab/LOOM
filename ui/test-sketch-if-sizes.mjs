// An if-then-else typed in a size box is read as the model reads it (audit DM-076): one reader for the sketch box, the feature panel and the hints.
import test from 'node:test';
import assert from 'node:assert/strict';
import { evalDimension, evalAngle, dimensionText } from './src/sketch/sketchModel.js';
import { evaluateExpression } from './src/mtValues.js';
import { addUnits, evaluateHint } from './src/expressionHints.js';

const parameters = [{ name: 'w', type: 'Length', default: '60 mm' }, { name: 'n', type: 'Integer', default: '0' }, { name: 'thick', type: 'Boolean', default: 'true' }, { name: 'kind', type: 'String', default: '"round"' }];
const mm = text => Number((evalDimension(text, parameters) * 1000).toFixed(6));

test('if, then and else in a sketch size', () => {
  assert.equal(mm('if inputs.w > 50 mm then 12 mm else 8 mm'), 12);
  assert.equal(mm('if inputs.w < 50 mm then 12 mm else 8 mm'), 8);
  assert.equal(mm('rib = if inputs.w >= 60 mm then inputs.w / 10 else 8 mm'), 6, 'with a name of its own');
  assert.equal(mm('(if inputs.thick then 4 mm else 2 mm) + 1 mm'), 5);
  assert.equal(mm('if inputs.kind == "round" then 3 mm else 4 mm'), 3);
  assert.equal(mm('if inputs.w > 100 mm then 1 mm else if inputs.w > 50 mm then 2 mm else 3 mm'), 2, 'one after the other');
  assert.equal(mm('if not inputs.thick or inputs.n == 0 and inputs.w > 10 mm then 2 mm else 3 mm'), 2, 'not, and before or');
  assert.equal(mm('if inputs.n > 0 then inputs.w / inputs.n else 7 mm'), 7, 'the side not taken is not worked out');
  assert.equal(mm('if 100 mm + 200 mm == 300 mm then 1 mm else 2 mm'), 1, 'equal as the model says');
  assert.ok(Math.abs(evalAngle('if inputs.thick then 30 deg else 60 deg', parameters) - Math.PI / 6) < 1e-12);
});

test('a bare number is in the unit of the box, what is compared stays as typed', () => {
  assert.equal(dimensionText('if inputs.n > 3 then 5 else 10'), 'if inputs.n > 3 then 5 mm else 10 mm');
  assert.equal(dimensionText('rib = if inputs.n > 3 then 5 else 10', 'in'), 'rib = if inputs.n > 3 then 5 in else 10 in');
  assert.equal(mm('if inputs.n > 3 then 5 else 10'), 10);
  assert.equal(addUnits('10 + 5', 'mm'), '10 mm + 5 mm');
  assert.equal(addUnits('3 * 5 mm', 'mm'), '3 * 5 mm');
  assert.match(evaluateHint('if inputs.w > 50 mm then 12 else 8', 'Length', parameters).value, /12 mm/);
});

test('what the model refuses is not read either', () => {
  for (const text of ['if inputs.w then 1 mm else 2 mm', 'if inputs.w > 3 then 1 mm else 2 mm', 'if inputs.thick then 1 mm', 'if inputs.thick then 1 mm else 2 deg', 'if inputs.thick then 1 mm else nothing', 'inputs.w > 50 mm', 'true', '1 mm + true'])
    assert.ok(Number.isNaN(evalDimension(text, parameters)), text);
});

test('arithmetic is as it was', () => {
  const value = text => evaluateExpression(text, () => null).value;
  assert.equal(value('2 + 3 * 4 - 6 / 2'), 11);
  assert.equal(value('2 - 3 - 4'), -5);
  assert.equal(value('24 / 4 / 2'), 3);
  assert.equal(value('-2 * (3 + 1)'), -8);
  assert.equal(value('7 % 3'), 1);
  assert.equal(value('max(2, 3 + 1)'), 4);
  assert.throws(() => value('2 +'));
  assert.throws(() => value('(2'));
  assert.throws(() => value('1 / 0'));
});
