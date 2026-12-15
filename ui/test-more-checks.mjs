import test from 'node:test';
import assert from 'node:assert/strict';
import { blankStack, newlyOutside, readTolerance, stackBar, stackForm, stackOf, watchChoices, watchForm, watchOf } from './src/moreChecks.js';

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-12, `${a} is not ${b}`);

test('a tolerance as people write it', () => {
  near(readTolerance('0.1', 0.001).minus_m, 0.0001);
  near(readTolerance('+0.2 -0.1', 0.001).plus_m, 0.0002);
  near(readTolerance('+0,2/-0,1', 0.001).minus_m, 0.0001);
  assert.deepEqual(readTolerance('ISO 2768-m', 0.001), { iso: 'm' });
  assert.deepEqual(readTolerance('iso f', 0.001), { iso: 'f' });
  assert.equal(readTolerance('tight', 0.001), null);
  assert.deepEqual(readTolerance('', 0.001), {});      // empty: the model's own tolerance (DM-095, DM-099)
  assert.deepEqual(readTolerance('H7', 0.001), { tolerance: 'H7' });
  assert.deepEqual(readTolerance('H7/g6', 0.001), { tolerance: 'H7/g6' });
  assert.deepEqual(readTolerance('position 0.01', 0.0254), { tolerance: 'position 0.254' });
  assert.deepEqual(readTolerance('tilt 0.5 deg', 0.001), { tolerance: 'tilt 0.5 deg' });
});

test('the stack form goes to the server and back', () => {
  const form = { name: 'Lid gap', low: '0', high: '', rows: [{ adds: true, name: 'box', size: 'depth', tolerance: 'ISO m' }, { adds: false, name: 'lid', size: '38', tolerance: '+0.2 -0.1' }, { adds: false, name: '', size: '', tolerance: '' }] };
  const { stack } = stackOf(form, [{ name: 'depth', size_m: 0.04 }], 0.001);
  assert.equal(stack.rows.length, 2);
  assert.equal(stack.rows[0].parameter, 'depth');
  assert.equal(stack.low_m, 0);
  assert.equal('high_m' in stack, false);
  assert.deepEqual(stackForm(stack, 0.001).rows, form.rows.slice(0, 2));
  assert.match(stackOf({ ...form, rows: [{ adds: true, name: 'x', size: 'depht', tolerance: '' }] }, [], 0.001).problem, /Row 1/);
  assert.equal(stackOf(blankStack(), [], 0.001).problem, '');
});

test('the result bar holds the limits and the zero line', () => {
  const bar = stackBar({ low_m: 0, high_m: null, worst_m: [-0.0001, 0.0009], statistical_m: [0.0001, 0.0007], nominal_m: 0.0004 });
  assert.equal(bar.limit[1], 100);
  assert.ok(bar.worst[0] < bar.zero && bar.zero < bar.likely[0] && bar.likely[1] < bar.worst[1]);
});

const KNOWN = [{ id: 'geometry.mass', label: 'Mass', args: {}, outputs: [{ quantity: 'mass', unit: 'kg', kind: 'number' }, { quantity: 'size_x', unit: 'm', kind: 'number' }] },
  { id: 'geometry.gap', label: 'Gap', args: { a: { type: 'text' }, b: { type: 'text' } }, outputs: [{ quantity: 'gap', unit: 'm', kind: 'number' }] },
  { id: 'model.builds', label: 'Builds', args: {}, outputs: [{ quantity: 'builds', unit: '', kind: 'bool', description: 'It builds' }, { quantity: 'log', unit: '', kind: 'text' }] }];

test('what can be watched: the usual ones first, every number once, no text', () => {
  const groups = watchChoices(KNOWN);
  assert.deepEqual(groups.map(([name]) => name), ['Often watched', 'Builds']);
  assert.deepEqual(groups[0][1].map(item => item.label), ['Mass', 'Size along X', 'Gap between two parts']);
  assert.equal(groups[1][1].length, 1);
});

test('a watched gap: limits in the shown unit, the parts asked for', () => {
  const gap = watchChoices(KNOWN)[0][1][2];
  assert.match(watchOf({ args: { a: 'lid' }, low: '1' }, gap, 'p', 0.001).problem, /second part/);
  const { row } = watchOf({ args: { a: 'lid', b: 'box' }, low: '1', high: '' }, gap, 'p', 0.001);
  near(row.low, 0.001);
  assert.equal(watchForm({ ...row, unit: 'm' }, 0.001).low, '1');
});

test('a warning only when a value leaves its range', () => {
  const ok = [{ name: 'a', state: 'ok' }], high = [{ name: 'a', state: 'high' }];
  assert.deepEqual(newlyOutside(ok, high), ['a']);
  assert.deepEqual(newlyOutside(high, high), []);
  assert.deepEqual(newlyOutside(null, high), []);
});

test('a row without a tolerance is named: it counts as exact', async () => {
  const { exactRows } = await import('./src/moreChecks.js');
  assert.equal(exactRows([{ name: 'lid', plus_m: 0.0001, minus_m: 0 }, { name: 'box', plus_m: 0, minus_m: 0 }, { name: '', plus_m: 0, minus_m: 0 }]), 'No tolerance for box, row 3: counted as exact. Type one.');
  assert.equal(exactRows([{ name: 'lid', plus_m: 0, minus_m: 0.0001 }]), '');
});
