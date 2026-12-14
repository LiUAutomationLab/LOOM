import assert from 'node:assert/strict';
import test from 'node:test';
import { domainFor, numberAt, scrubbed, stepFor } from './src/mtScrub.js';

const LINE = '    parameter Length wall domain [0.0005 m,0.02 m] default 0.003 m;';

test('the number under the pointer, with its unit; names with digits are not numbers', () => {
  const at = LINE.indexOf('0.003');
  assert.deepEqual(numberAt(LINE, at + 2), { from: at, to: at + 5, value: 0.003, unit: 'm', decimals: 3 });
  assert.equal(numberAt(LINE, LINE.indexOf('m;')).value, 0.003);   // the unit belongs to the number
  assert.equal(numberAt('  box2.x = 4;', 5), null);                // `box2` is a name
  assert.deepEqual(numberAt('  a.angle = 30 deg;', 13), { from: 12, to: 14, value: 30, unit: 'deg', decimals: 0 });
});

test('steps: 1 mm for a length in any unit, 0.5° for an angle, the last decimal for a plain number', () => {
  assert.deepEqual(stepFor({ value: 0.12, unit: 'm', decimals: 2 }), { step: 0.001, decimals: 3 });
  assert.deepEqual(stepFor({ value: 40, unit: 'mm', decimals: 0 }), { step: 1, decimals: 0 });
  assert.deepEqual(stepFor({ value: 0.003, unit: 'm', decimals: 3 }), { step: 0.0001, decimals: 4 });   // under 10 mm: 0.1 mm
  assert.deepEqual(stepFor({ value: 3, unit: 'mm', decimals: 0 }), { step: 0.1, decimals: 1 });
  assert.deepEqual(stepFor({ value: 30, unit: 'deg', decimals: 0 }), { step: 0.5, decimals: 1 });
  assert.deepEqual(stepFor({ value: 4, unit: '', decimals: 0 }), { step: 1, decimals: 0 });
  assert.deepEqual(stepFor({ value: 0.25, unit: '', decimals: 2 }), { step: 0.01, decimals: 2 });
});

test('dragging: 4 px per step, Shift ten times as far, fixed decimals', () => {
  const number = { value: 0.12, unit: 'm', decimals: 2 };
  assert.equal(scrubbed(number, 0).text, '0.120');
  assert.equal(scrubbed(number, 40).text, '0.130');               // 10 steps of 1 mm
  assert.equal(scrubbed(number, -40, { coarse: true }).text, '0.020');
  assert.equal(scrubbed({ value: 30, unit: 'deg', decimals: 0 }, 8).text, '31.0');
});

test("a parameter's default stops at its domain, in the default's own unit", () => {
  const at = LINE.indexOf('0.003');
  const domain = domainFor(LINE, at, 'm');
  assert.equal(domain.min, 0.0005); assert.equal(domain.max, 0.02);
  assert.equal(scrubbed({ value: 0.003, unit: 'm', decimals: 3 }, 40, { domain }).text, '0.0040');   // 10 steps of 0.1 mm
  assert.deepEqual(scrubbed({ value: 0.003, unit: 'm', decimals: 3 }, 40000, { domain }), { value: 0.02, text: '0.0200', limit: 'max' });
  assert.deepEqual(scrubbed({ value: 0.003, unit: 'm', decimals: 3 }, -4000, { domain }), { value: 0.0005, text: '0.0005', limit: 'min' });   // a limit is written exactly
  const mm = '    parameter Length gap domain [1 mm, 0.05 m] default 12 mm;';
  assert.deepEqual(domainFor(mm, mm.indexOf('12'), 'mm'), { min: 1, max: 50, text: '1 mm – 0.05 m' });
  assert.equal(domainFor(LINE, LINE.indexOf('0.0005'), 'm'), null);   // the bounds themselves are not limited
  assert.equal(domainFor('    let x = 3 m;', 12, 'm'), null);
});
