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
  // a zero default starts on a span around it, or on the parameter's domain (audit EXP-005: it used to start empty, Run greyed)
  assert.deepEqual(sweepRange('0 mm'), { from: '0 mm', to: '100 mm' });
  assert.deepEqual(sweepRange('0 deg', { domain: ['-360 deg', '360 deg'] }), { from: '-360 deg', to: '360 deg' });
  assert.deepEqual(sweepRange('0 deg'), { from: '-45 deg', to: '45 deg' });
  // kept inside the domain, a count kept whole
  assert.deepEqual(sweepRange('40 mm', { domain: ['30 mm', '50 mm'] }), { from: '30 mm', to: '50 mm' });
  assert.deepEqual(sweepRange('5', { type: 'Integer', domain: ['1', '6'] }), { from: '3', to: '6' });
  assert.deepEqual(sweepRange('2 * w'), { from: '', to: '' });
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

test('a count is swept in whole numbers, each once; ° is written deg (audit EXP-003, EXP-004, EXP-010)', () => {
  const made = sweepValues('2', '6', 6, '', { integer: true });
  assert.deepEqual(made.values, ['2', '3', '4', '5', '6']);
  assert.match(made.note, /5 whole numbers/);
  assert.deepEqual(sweepValues('0°', '90°', 3, 'deg').values, ['0 deg', '45 deg', '90 deg']);
  assert.match(sweepValues('1', '1.000001', 3, '').note, /too narrow/);   // values that print the same come once, and it says so
  assert.deepEqual(sweepValues('1 mm', '1 mm', 3, 'mm').values, ['1 mm']);
});

test('figures share one formatter in the document units and say when mass leaves bodies out (EXP-008, EXP-022)', async () => {
  const { figureTexts, compareRows, resultCsv, sweepSeries } = await import('./src/sweepValues.js');
  const row = { ok: true, volume: 2e-6, mass: 0.0158, weighed: 3, solids: 7, size: [0.06, 0.05, 0.04] };
  assert.deepEqual(figureTexts(row, { units: 'mm', decimals: 1, mass: 'g' }).map(item => item.text), ['2,000.0 mm³', '15.8 g (3 of 7 bodies)', '60.0 × 50.0 × 40.0 mm']);
  const rows = compareRows([row, { ...row, mass: 0.02 }], { units: 'cm', mass: 'kg' });
  assert.equal(rows.find(item => item.id === 'mass').label, 'Mass (kg) (3 of 7 bodies)');
  assert.deepEqual(rows.find(item => item.id === 'volume').cells, [2, 2]);
  const extra = [{ id: 'geometry.stability:tip_angle', label: 'Tip angle', unit: 'deg' }];
  const swept = [{ value: '1 mm', ok: true, volume: 1e-6, measures: { 'geometry.stability:tip_angle': { value: 12.5, unit: 'deg' } } }, { value: '2 mm', ok: false, refused: true, error: 'outside' }];
  assert.deepEqual(sweepSeries(swept, 'geometry.stability:tip_angle', null, extra).map(point => [point.y, Boolean(point.refused)]), [[12.5, false], [null, true]]);
  const csv = resultCsv(swept, 'w', null, extra).split('\n');
  assert.equal(csv[0], 'w,result,Volume (cm³),Tip angle (deg),note');
  assert.equal(csv[2], '2 mm,refused,,,outside');
});

test('a sweep becomes an Optimise study in the parameter\'s own unit (EXP-070)', async () => {
  const { studyFromSweep } = await import('./src/sweepValues.js');
  const row = { name: 'width', default: '120 mm' };
  assert.deepEqual(studyFromSweep('A/B.mt', { parameter: 'width', from: '180 mm', to: '60', steps: '5' }, row), { path: 'A/B.mt', parameter: 'width', from: 60, to: 180, steps: 5 });
  assert.equal(studyFromSweep('A/B.mt', { parameter: 'width', from: '0.06 m', to: '180 mm', steps: '5' }, row), null);
  assert.equal(studyFromSweep('A/B.mt', { parameter: 'q', from: '0°', to: '90 deg', steps: '3' }, { default: '0 deg' }).to, 90);
});

test('the Brief on a sweep: what an item breaks, the chart lines, the measures asked for (EXP-052)', async () => {
  const { briefBroken, briefLines, withBriefMeasures } = await import('./src/sweepValues.js');
  const limits = [{ id: 'R1', title: 'Light', measure: 'geometry.mass:mass', op: '<=', limit: 40, unit: 'kg' }, { id: 'R2', title: 'Fits', measure: 'bodies.values:x', op: 'between', limit: 1, limit_high: 2, unit: 'm' }];
  const item = { ok: true, measures: { 'geometry.mass:mass': { value: 45 }, 'bodies.values:x': { value: 1.5 } } };
  assert.deepEqual(briefBroken(item, limits).map(limit => limit.id), ['R1']);
  assert.deepEqual(briefBroken({ ok: true, measures: {} }, limits), []);
  assert.deepEqual(briefLines(limits, { mass: 'kg' }).map(line => line.y), [40, 40, 1, 2]);
  assert.deepEqual(withBriefMeasures([{ id: 'geometry.mass:mass', label: 'Mass' }], limits).map(item => item.id), ['geometry.mass:mass', 'bodies.values:x']);
});
