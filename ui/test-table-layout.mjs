import assert from 'node:assert/strict';
import test from 'node:test';
import { defaultView, swapView, tableLayout, tableNotes } from './src/documents/tableLayout.js';

const cell = text => ({ text });
const row = (labels, value, extra = {}) => ({ cells: [...labels.map(cell), cell(value)], ...extra });
const touch = {
  axes: [{ name: 'Body contact', members: ['External', 'Internal'] }, { name: 'Condition', members: ['Normal', 'Single fault'] }, { name: 'Type', members: ['Isolated', 'Non-isolated'] }],
  values: ['Max current [mA]'],
  rows: [row(['External', 'Normal', 'Isolated'], '0.1'), row(['External', 'Normal', 'Non-isolated'], '0.1'),
         row(['External', 'Single fault', 'Isolated'], '0.5'), row(['External', 'Single fault', 'Non-isolated'], '0.5'),
         row(['Internal', 'Normal', 'Isolated'], '0.01', { marks: ['a'] }), row(['Internal', 'Normal', 'Non-isolated'], 'Not allowed'),
         row(['Internal', 'Single fault', 'Isolated'], '0.05'), row(['Internal', 'Single fault', 'Non-isolated'], 'Not allowed')],
  read: { key: ['Body contact', 'Condition', 'Type'], absent: { 'Not allowed': 'forbidden' }, marks: { a: { on: 'Max current', text: 'Tested cold' } }, between: 'refuse' },
};

test('the last axis runs across under one merged heading, the others run down', () => {
  const layout = tableLayout(touch);
  assert.deepEqual(layout.head[0].map(h => [h.text, h.colSpan, h.rowSpan]), [['Body contact', undefined, 2], ['Condition', undefined, 2], ['Max current [mA]', 2, undefined]]);
  assert.deepEqual(layout.head[1].map(h => h.text), ['Isolated', 'Non-isolated']);
  assert.equal(layout.across, 'Type');
  assert.equal(layout.body.length, 4);
});

test('a label spans the rows of its block, written once', () => {
  const body = tableLayout(touch).body;
  assert.deepEqual(body[0].filter(c => c.kind === 'label').map(c => [c.text, c.rowSpan]), [['External', 2], ['Normal', undefined]]);
  assert.deepEqual(body[1].filter(c => c.kind === 'label').map(c => c.text), ['Single fault']);   // External is not written again
  assert.deepEqual(body[2].filter(c => c.kind === 'label').map(c => [c.text, c.rowSpan]), [['Internal', 2], ['Normal', undefined]]);
});

test('one value printed for both columns is one spanning cell, and a different one is not merged', () => {
  const body = tableLayout(touch).body;
  const values = r => r.filter(c => c.kind !== 'label');
  assert.deepEqual(values(body[0]).map(c => [c.cell.text, c.colSpan]), [['0.1', 2]]);
  assert.equal(values(body[0])[0].title, 'Isolated and Non-isolated: one value');
  assert.deepEqual(values(body[2]).map(c => [c.cell.text, c.colSpan]), [['0.01', undefined], ['Not allowed', undefined]]);
  assert.equal(tableLayout(touch).merged, 2);
});

test('a footnote mark and the meaning of a symbol travel with the cell', () => {
  const body = tableLayout(touch).body;
  assert.deepEqual(body[2].filter(c => c.kind === 'value')[0].marks, [{ marker: 'a', text: 'Tested cold' }]);
  assert.equal(body[2].filter(c => c.kind === 'value')[1].means, 'forbidden');
  assert.deepEqual(tableNotes(touch).map(n => [n.kind, n.label, n.text]), [['mark', 'a', 'Tested cold (Max current)'], ['absent', 'Not allowed', 'forbidden'], ['key', 'a question names', 'Body contact, Condition, Type']]);
});

test('one axis is a plain table; two lines for one cell and no axes are not drawn as a grid', () => {
  const one = tableLayout({ axes: [{ name: 'Size', members: ['M5'] }], values: ['Torque'], rows: [{ cells: [cell('M5'), cell('3')] }] });
  assert.deepEqual(one.head[0].map(h => h.text), ['Size', 'Torque']);
  const twice = { axes: [{ name: 'Joint', members: ['Flange'] }, { name: 'Type', members: ['a'] }], values: ['A'], rows: [row(['Flange', 'a'], '0.5'), row(['Flange', 'a'], '0.2')] };
  assert.equal(tableLayout(twice), null);
  assert.equal(tableLayout({ columns: ['A'], rows: [{ cells: [cell('x')] }] }), null);
});

const torque = {
  axes: [{ name: 'Material', members: ['Steel', 'Aluminium'] }, { name: 'Size', members: ['M5', 'M6'] }],
  values: ['Torque [Nm]'],
  rows: [row(['Steel', 'M5'], '3.4'), row(['Steel', 'M6'], '5.9'), row(['Aluminium', 'M5'], '2.0'), row(['Aluminium', 'M6'], '3.5')],
};

test('a view written in the table decides what runs across, and swapping it draws the same cells the other way round', () => {
  const normal = tableLayout(torque);   // no view: the last axis (Size) runs across
  assert.deepEqual(normal.head[1].map(h => h.text), ['M5', 'M6']);
  assert.deepEqual(normal.body.map(r => r[0].text), ['Steel', 'Aluminium']);
  const swapped = tableLayout({ ...torque, view: { across: ['Material'], down: ['Size'] } });
  assert.deepEqual(swapped.head[1].map(h => h.text), ['Steel', 'Aluminium']);
  assert.deepEqual(swapped.body.map(r => [r[0].text, ...r.slice(1).map(c => c.cell.text)]), [['M5', '3.4', '2.0'], ['M6', '5.9', '3.5']]);
  assert.deepEqual(tableLayout(torque, swapView(defaultView(torque))).head[1].map(h => h.text), ['Steel', 'Aluminium']);
});

test('two axes across make nested headings, the outer one spanning the inner', () => {
  const layout = tableLayout(touch, { across: ['Condition', 'Type'], down: ['Body contact'] });
  assert.deepEqual(layout.head.map(r => r.map(h => [h.text, h.colSpan])), [
    [['Body contact', undefined], ['Max current [mA]', 4]],
    [['Normal', 2], ['Single fault', 2]],
    [['Isolated', undefined], ['Non-isolated', undefined], ['Isolated', undefined], ['Non-isolated', undefined]]]);
  assert.deepEqual(layout.body.map(r => r.filter(c => c.kind !== 'label').map(c => [c.cell.text, c.colSpan])), [[['0.1', 2], ['0.5', 2]], [['0.01', undefined], ['Not allowed', undefined], ['0.05', undefined], ['Not allowed', undefined]]]);
});

test('every axis down gives a plain list of rows, and a view that does not name the axes is not drawn', () => {
  const layout = tableLayout(torque, { across: [], down: ['Material', 'Size'] });
  assert.equal(layout.body.length, 4);
  assert.deepEqual(layout.body[0].map(c => c.text ?? c.cell.text), ['Steel', 'M5', '3.4']);
  assert.equal(tableLayout(torque, { across: ['Nope'], down: ['Material'] }), null);
  assert.equal(tableLayout(torque, { across: ['Size'], down: ['Size'] }), null);
});
