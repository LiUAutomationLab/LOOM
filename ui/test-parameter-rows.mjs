// The parameter list: value beside an equation, limits of a tolerance, typed values, what a table changes (dimensioning audit 2026-12-13).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { anyTolerance, limitsOf, tableSummary, typedValue, valueBeside } from './src/parameterRows.js';
import { parametersCsv, parametersJson } from './src/p6/configTools.js';
import { plainSource, readSource } from './testSource.mjs';

const mm = { units: 'mm', decimals: 2 };
test('an equation says what it is worth, a plain number does not repeat itself', () => {
  assert.equal(valueBeside({ default: 'configuration.w / 2', value: 20, unit: 'mm' }, mm), '= 20 mm');
  assert.equal(valueBeside({ default: 'configuration.w / 2', value: 25.4, unit: 'mm' }, { units: 'in', decimals: 2 }), '= 1 in');
  assert.equal(valueBeside({ default: 'configuration.a / 2', value: 15, unit: 'deg' }, mm), '= 15°');
  assert.equal(valueBeside({ default: '40 mm', value: 40, unit: 'mm' }, mm), '');
  assert.equal(valueBeside({ default: 'configuration.w / 2' }, mm), '');
});
test('the limits under a tolerance show thousandths', () => {
  assert.equal(limitsOf({ tolerance: 'H7', tolerance_kind: 'fit', unit: 'mm', smallest: 20, largest: 20.021 }, mm), '20 mm to 20.021 mm');
  assert.equal(limitsOf({ tolerance: 'min', tolerance_kind: 'min', unit: 'mm', smallest: 20, largest: null }, mm), '20 mm or more');
  assert.equal(limitsOf({ tolerance: 'basic', tolerance_kind: 'basic', unit: 'mm', smallest: 20, largest: 20 }, mm), 'exact');
  assert.equal(limitsOf({}, mm), '');
  assert.equal(anyTolerance([{ tolerance: 'basic', tolerance_kind: 'basic' }]), false);
});
test('typed values, and the summary of a table', () => {
  assert.equal(typedValue('60,5 mm', 'Length'), '60.5 mm');
  assert.equal(typedValue('3/8', 'Length', 'in'), '0.375 in');
  assert.equal(tableSummary([{ change: 'changed' }, { change: 'same' }, { change: 'changed' }]), '2 changed, 1 as they are');
});
test('a tolerance and a note go out and can come back', () => {
  const rows = [{ name: 'w', type: 'Length', default: '20 mm', tolerance: 'H7', note: 'seat', users: ['box'] }];
  assert.equal(parametersCsv(rows), 'name,type,expression,tolerance,note,used by\nw,Length,20 mm,H7,seat,box\n');
  assert.equal(JSON.parse(parametersJson(rows))[0].tolerance, 'H7');
});
test('the window renames, reads a table and shows the limits', () => {
  const dialog = readSource(new URL('./src/ParametersDialog.jsx', import.meta.url), 'utf8'), table = readSource(new URL('./src/ParameterTable.jsx', import.meta.url), 'utf8');
  for (const command of ['parameter.rename', 'parameter.tolerance', 'parameter.note', 'parameter.table_changes', 'parameter.read_table']) assert.ok(table.includes(`'${command}'`), command);
  assert.ok(dialog.includes("'parameter.build_at'") && dialog.includes('!previewing.lookOnly'));
});

test('the answer of Check a fit goes when what it was asked with changes, and the window says when the parameters are not read yet', async () => {
  const { readFile } = await import('node:fs/promises');
  const table = await readFile(new URL('./src/ParameterTable.jsx', import.meta.url), 'utf8'), dialog = plainSource(await readFile(new URL('./src/ParametersDialog.jsx', import.meta.url), 'utf8'));
  assert.match(table, /ticket\.current \+= 1; setSaid\(null\)/);
  assert.match(table, /mine === ticket\.current\) setSaid/);
  assert.match(dialog, /tools\.modulesFor !== tools\.path \? 'Reading the parameters…'/);
});
