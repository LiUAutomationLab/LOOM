import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { indexSource } from './src/mtSymbols.js';
import { evaluateExpression, formatQuantity, letValues } from './src/mtValues.js';

const none = () => null;

test('MT arithmetic: units, like-unit rules and sin/cos on angles, as in mt_compute.py', () => {
  assert.deepEqual(evaluateExpression('2 m + 50 cm', none), { value: 2.5, dimension: 'length' });
  assert.equal(evaluateExpression('3 * 20 mm', none).value.toFixed(6), '0.060000');
  assert.deepEqual(evaluateExpression('1 m / 50 cm', none), { value: 2, dimension: 'scalar' });
  assert.equal(evaluateExpression('cos(60 deg)', none).value.toFixed(9), '0.500000000');
  assert.equal(evaluateExpression('-(1 m - 3 m)', none).value, 2);
  for (const bad of ['1 m + 2', '1 m * 2 m * 3 m * 4 m', 'cos(1 m)', 'sqrt(4 mm)', 'a + 1', '1 m /', '2 / 0', 'x.solid']) {
    assert.throws(() => evaluateExpression(bad, none), bad);
  }
});

test('the shared case table (tests/fixtures/mt_arithmetic_cases.json): a hint is the server value or none, errors give none', () => {
  const { cases } = JSON.parse(fs.readFileSync(new URL('../tests/fixtures/mt_arithmetic_cases.json', import.meta.url), 'utf8'));
  for (const item of cases) {
    if (item.error) { assert.throws(() => evaluateExpression(item.expression, none), item.expression); continue; }
    let result;
    try { result = evaluateExpression(item.expression, none); } catch { continue; }   // no hint is allowed; a wrong one is not
    assert.equal(result.dimension, item.dimension, item.expression);
    assert.ok(Math.abs(result.value - item.value) <= 1e-9 * Math.max(1, Math.abs(item.value)), `${item.expression}: ${result.value}`);
  }
  for (const item of cases.filter(c => !c.error)) assert.doesNotThrow(() => evaluateExpression(item.expression, none), item.expression);
});

test('formatting follows the file: lengths in its unit, angles in degrees', () => {
  assert.equal(formatQuantity({ value: 0.2345678, dimension: 'length' }, 'mm'), '234.57 mm');
  assert.equal(formatQuantity({ value: Math.PI / 2, dimension: 'angle' }), '90 deg');
  assert.equal(formatQuantity({ value: 0.5, dimension: 'scalar' }), '0.5');
});

const SOURCE = `MT Frame {
  methodSignature { value Length width source configuration.width; value Angle tilt source configuration.tilt; }
  configuration {
    parameter Length width domain [0 m,1 m] default 0.5 m;
    parameter Angle tilt domain [0 deg,90 deg] default 60 deg;
  }
  algorithm {
    let Length half = inputs.width / 2;
    let Length run = half * cos(inputs.tilt) + 10 mm;
    let Real ratio = run / inputs.width;
    let Angle wrong = half;
    module Geometry.Solids.Box box; box.x = half;
    let Length side = box.x;
    for each i in [1, 2] { let Length inner = half; }
  }
}`;

test('top-level lets get a hint after their `;`; module outputs, type mismatches and loop bodies do not', () => {
  const hints = letValues(indexSource(SOURCE));
  assert.deepEqual(hints.map(hint => `${hint.name} ${hint.text}`), ['half = 0.25 m', 'run = 0.135 m', 'ratio = 0.27']);
  assert.equal(SOURCE[hints[0].at - 1], ';');
});

test('the Bicycle frame lets resolve from its parameter defaults', () => {
  const text = fs.readFileSync(new URL('../model_library/User Library/Bicycle/Bicycle.mt', import.meta.url), 'utf8');
  const stx = letValues(indexSource(text)).find(hint => hint.name === 'stx');
  // stx = bbX - seatLen * cos(seatAngle) = 0.41 - 0.56 * cos(73.5 deg)
  assert.equal(stx.text, `= ${Number((0.41 - 0.56 * Math.cos(73.5 * Math.PI / 180)).toPrecision(5))} m`);
});

// The maths functions (the table in mtstudio/language/mt_math.py)
{
  const q = text => { try { return evaluateExpression(text, () => null); } catch { return null; } };
  const near = (a, b) => Math.abs(a - b) < 1e-9;
  const cases = [['sqrt(16)', 4, 'scalar'], ['pow(2, 10)', 1024, 'scalar'], ['min(30 mm, 2 cm, 0.05 m)', 0.02, 'length'], ['hypot(30 mm, 40 mm)', 0.05, 'length'],
    ['atan2(1 m, 1 m)', Math.PI / 4, 'angle'], ['mod(0 - 1, 3)', 2, 'scalar'], ['round(2.5)', 3, 'scalar'], ['tan(45 deg)', 1, 'scalar'], ['asin(1)', Math.PI / 2, 'angle'],
    ['abs(0 mm - 12 mm)', 0.012, 'length'], ['log10(1000)', 3, 'scalar'], ['ln(1)', 0, 'scalar'],
    ['degrees(90 deg)', 90, 'scalar'], ['radians(180)', Math.PI, 'scalar'], ['radians(90 deg)', Math.PI / 2, 'scalar']];
  for (const [text, value, dimension] of cases) { const r = q(text); if (!r || !near(r.value, value) || r.dimension !== dimension) { console.error('FAIL math', text, r); process.exit(1); } }
  for (const text of ['sqrt(4 mm)', 'sin(0.5)', 'min(1 mm, 30 deg)', 'pow(2 mm, 2)', 'min(1 mm)', 'mod(1, 0)', 'degrees(3 mm)']) if (q(text)) { console.error('FAIL math should refuse', text); process.exit(1); }
  console.log('ok maths functions');
}
