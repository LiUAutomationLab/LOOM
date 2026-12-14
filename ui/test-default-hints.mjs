import test from 'node:test';
import assert from 'node:assert/strict';
import { indexSource } from './src/mtSymbols.js';
import { omittedDefaults } from './src/mtValues.js';

const classes = new Map([['Geometry.Hardware.HoleWizard', { inputs: [
  { name: 'solid', type: 'Solid', kind: 'geometry', required: true },
  { name: 'at', type: 'Point', kind: 'value', required: true, default: null },
  { name: 'size', type: 'String', kind: 'value', default: '"M6"' },
  { name: 'kind', type: 'String', kind: 'value', default: '"simple"' },
  { name: 'depth', type: 'Length', kind: 'value', default: '0 m' },
  { name: 'list', type: 'List<Point>', kind: 'value', default: '[]' },
] }]]);

const text = [
  'MT M {', '  algorithm {',
  '    module Geometry.Hardware.HoleWizard hole2;',
  '    hole2.solid = plate.solid;',
  '    hole2.size = "M8";',
  '  }', '}', ''].join('\n');

test('a module lists the inputs it leaves at their default, and not the ones it binds or the lists', () => {
  const hints = omittedDefaults(text, indexSource(text), classes);
  assert.equal(hints.length, 1);
  assert.deepEqual(hints[0].items, ['kind = "simple"', 'depth = 0 m']);
  assert.equal(hints[0].module, 'hole2');
  assert.equal(text[hints[0].at], '\n');
});

test('a class the editor does not know gets no hint', () => {
  assert.deepEqual(omittedDefaults(text, indexSource(text), new Map()), []);
});
