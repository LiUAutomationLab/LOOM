// Configuration inputs (EXP-058): the cell lines and the combination names the Inputs page shows.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cellLines, combinationNames, newInput, readCellLines } from './src/p6/configInputs.js';

test('option cells read and written as parameter = value lines', () => {
  assert.equal(cellLines({ values: { width: '40 mm', count: '3' } }), 'width = 40 mm\ncount = 3');
  const read = readCellLines('width = 40 mm\n\nnope\nheight = 2 m', [{ name: 'width' }]);
  assert.deepEqual(read.values, { width: '40 mm' });
  assert.equal(read.problems.length, 2);
});

test('combination names match the server: lists by option, checks by the input name', () => {
  const inputs = [{ name: 'Size', kind: 'list', options: [{ name: 'S' }, { name: 'L' }] }, { name: 'Lid', kind: 'check', options: [{ name: 'Off' }, { name: 'On' }] }];
  assert.deepEqual(combinationNames(inputs), ['S', 'S · Lid', 'L', 'L · Lid']);
  assert.deepEqual(combinationNames([inputs[1]]), ['Base', 'Lid']);
  assert.equal(newInput(inputs, 'check').options.length, 2);
});

test('an option also suppresses or builds steps and sets materials and colours (EXP-058)', () => {
  const read = readCellLines('width = 40 mm\nsuppress lid\nbuild fillet1\nmaterial body = Steel\ncolour body = #c03030\nsuppress nope', [{ name: 'width' }], ['lid', 'fillet1', 'body']);
  assert.deepEqual(read.values, { width: '40 mm' });
  assert.deepEqual(read.features, { lid: true, fillet1: false });
  assert.deepEqual(read.materials, { body: 'Steel' });
  assert.deepEqual(read.appearances, { body: '#c03030' });
  assert.equal(read.problems.length, 1);
  assert.equal(cellLines({ values: { width: '40 mm' }, features: { lid: true }, materials: { body: 'Steel' } }), 'width = 40 mm\nsuppress lid\nmaterial body = Steel');
});
