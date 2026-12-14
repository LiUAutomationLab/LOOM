import assert from 'node:assert/strict';
import test from 'node:test';
import { StringStream } from '@codemirror/language';
import { mtStream } from './src/mtLanguage.js';

// Run the MT tokenizer over lines and list [text, token] for every non-space piece.
function tokens(...lines) {
  const state = mtStream.startState(), out = [];
  for (const line of lines) {
    const stream = new StringStream(line, 2, 2);
    while (!stream.eol()) {
      const style = mtStream.token(stream, state);
      const text = stream.current();
      if (text.trim()) out.push([text, style]);
      stream.start = stream.pos;
    }
  }
  return out;
}
const kindOf = (list, text) => list.find(([piece]) => piece === text)?.[1];

test('a module line: the whole class path is a type, the instance name is a variable', () => {
  const list = tokens('module Geometry.Points.PointXYZ pedal; pedal.x = (0 m - inputs.crankLen);');
  for (const part of ['Geometry', 'Points', 'PointXYZ']) assert.equal(kindOf(list, part), 'typeName', part);
  assert.equal(list.find(([piece, kind]) => piece === 'pedal' && kind)[1], 'variableName');
  assert.equal(kindOf(list, 'x'), 'propertyName');
  assert.equal(kindOf(list, 'inputs'), 'namespace');
  assert.equal(kindOf(list, 'crankLen'), 'propertyName');
  assert.equal(kindOf(list, 'm'), 'unit');
  assert.equal(kindOf(list, '='), 'operator');
});

test('a section name opens a block only before {; as a prefix it is a namespace', () => {
  assert.equal(kindOf(tokens('configuration {'), 'configuration'), 'definitionKeyword');
  const list = tokens('value Length wheelbase source configuration.wheelbase;');
  assert.equal(kindOf(list, 'configuration'), 'namespace');
  assert.equal(kindOf(list, 'value'), 'keyword');
  assert.equal(kindOf(list, 'Length'), 'typeName');
});

test('calls, constants, comments, strings and generic brackets', () => {
  const list = tokens('let List<Solid> parts = []; let Length a = inputs.r * cos(inputs.angle); let b = true; // note', 'summary "a \\"quoted\\" text";');
  assert.equal(kindOf(list, 'cos'), 'function');
  assert.equal(kindOf(list, 'true'), 'bool');
  assert.equal(kindOf(list, '<'), 'punctuation');
  assert.equal(kindOf(list, '>'), 'punctuation');
  assert.equal(kindOf(list, '*'), 'operator');
  assert.equal(kindOf(list, '// note'), 'comment');
  assert.equal(kindOf(list, '"a \\"quoted\\" text"'), 'string');
});

test('a comparison is still an operator, and a number after a dot is not a number', () => {
  const list = tokens('if a < b { x = c.0; }');
  assert.equal(kindOf(list, '<'), 'operator');
  assert.notEqual(kindOf(list, '0'), 'number');
});
