import test from 'node:test';
import assert from 'node:assert/strict';
import { sweepRange, sweepValues, unitOf } from './src/sweepValues.js';

// Pass 29: a sweep of a length typed as 100 mm ran at 100 m (the number input dropped the unit, and the server's unit is the default's: metres).
test('units typed with the values are kept', () => {
  assert.deepEqual(sweepValues('100 mm', '140 mm', 3, 'm').values, ['100 mm', '120 mm', '140 mm']);
});
test('a bare number is in the unit of the default', () => {
  assert.deepEqual(sweepValues('0.1', '0.14', 3, 'm').values, ['0.1 m', '0.12 m', '0.14 m']);
  assert.equal(unitOf('0.12 m'), 'm');
});
test('To is converted into the unit of From', () => {
  assert.deepEqual(sweepValues('100 mm', '0.14 m', 3, 'm').values, ['100 mm', '120 mm', '140 mm']);
  assert.deepEqual(sweepValues('0 deg', '3.14159265 rad', 3, 'deg').values, ['0 deg', '90 deg', '180 deg']);
});
test('a plain number parameter has no unit', () => {
  assert.deepEqual(sweepValues('1', '3', 3, '').values, ['1', '2', '3']);
});
test('bad input gives a message, not a run', () => {
  assert.ok(sweepValues('', '3', 3, 'm').error);
  assert.ok(sweepValues('1 mm', '2 deg', 3, 'm').error);
  assert.ok(sweepValues('1', '2', 1, 'm').error);
});

test('a sweep starts from a range around the default, so it can run at once', () => {
  assert.deepEqual(sweepRange('0.002 m'), { from: '0.001 m', to: '0.003 m' });
  assert.deepEqual(sweepRange('40 mm'), { from: '20 mm', to: '60 mm' });
  assert.deepEqual(sweepRange('8'), { from: '4', to: '12' });
  assert.deepEqual(sweepRange('-10 deg'), { from: '-15 deg', to: '-5 deg' });
  assert.deepEqual(sweepRange('0 mm'), { from: '', to: '' });
  assert.deepEqual(sweepRange(undefined), { from: '', to: '' });
  const { from, to } = sweepRange('0.002 m');
  assert.equal(sweepValues(from, to, 5, 'm').values.length, 5);
});

test('a sweep chart plots what the rows carry, with gaps where the model failed', async () => {
  const { sweepMeasures, sweepSeries, compareRows } = await import('./src/sweepValues.js');
  const rows = [{ value: '0.001 m', ok: true, volume: 2e-6, size: [0.06, 0.05, 0.04] }, { value: '0.002 m', ok: true, volume: 4e-6, size: [0.06, 0.05, 0.041] }, { value: '0.003 m', ok: false, error: 'no' }];
  assert.deepEqual(sweepMeasures(rows).map(item => item.id), ['volume', 'length', 'width', 'height']);   // no mass without a material
  assert.deepEqual(sweepSeries(rows, 'volume'), [{ x: 0.001, y: 2, ok: true, value: '0.001 m' }, { x: 0.002, y: 4, ok: true, value: '0.002 m' }, { x: 0.003, y: null, ok: false, value: '0.003 m' }]);
  assert.deepEqual(sweepSeries(rows, 'nope'), []);
  const withMass = [{ ...rows[0], mass: 0.0157 }];
  assert.ok(sweepMeasures(withMass).some(item => item.id === 'mass'));
  const compared = compareRows([{ name: 'A', ok: true, volume: 2e-6, size: [0.06, 0.05, 0.04] }, { name: 'B', ok: true, volume: 3e-6, size: [0.06, 0.05, 0.04] }, { name: 'C', ok: false }]);
  assert.deepEqual(compared[0], { id: 'volume', label: 'Volume (cm³)', cells: [2, 3, ''], differs: true });
  assert.equal(compared.find(row => row.id === 'length').differs, true);   // C did not build: '' differs from 60
  assert.deepEqual(compareRows([]), []);
});

test('the compare table lists suppressed features, materials and colours, not only values', async () => {
  const { configurationRows } = await import('./src/sweepValues.js');
  const table = configurationRows([
    { name: 'Standard', values: { h: '40 mm', w: '50 mm' }, features: { hole: false }, materials: { mat: 'Steel' } },
    { name: 'Tall', values: { h: '60 mm', w: '50 mm' }, features: { hole: true }, materials: { mat: 'Brass' }, appearances: { paint: '#00ff00' } },
  ]);
  assert.deepEqual(table.rows.map(row => [row.label, row.cells]), [['h', ['40 mm', '60 mm']], ['hole (feature)', ['built', 'suppressed']], ['mat material', ['Steel', 'Brass']], ['paint colour', ['', '#00ff00']]]);
  assert.equal(table.same, 1);   // w
  assert.deepEqual(configurationRows([]), { rows: [], same: 0 });
});
