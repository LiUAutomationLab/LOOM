// A word typed into a text field of a panel is sent as text.
import test from 'node:test';
import assert from 'node:assert/strict';
import { namesIn, plainText } from './src/plainText.js';

test('a plain word or designation gets its quotes', () => {
  for (const [typed, sent] of [['DN80', '"DN80"'], [' CW-001 ', '"CW-001"'], ['EN 1092-1 PN16', '"EN 1092-1 PN16"'], ['6', '"6"'], ['1/2', '"1/2"']]) assert.equal(plainText(typed, 'String'), sent);
});
test('an expression, a name of the model and other types stay as typed', () => {
  const names = namesIn([{ text: 'inputs.size', type: 'String' }, { text: 'cls.route', type: 'Route' }]);
  for (const typed of ['"DN80"', 'inputs.size', 'cls.spec', 'size', 'a + b', 'size = DN80', 'pick(a)', '', '[a, b]']) assert.equal(plainText(typed, 'String', names), typed);
  assert.equal(plainText('width', 'Length'), 'width');
  assert.equal(plainText('label', 'String', [], 'label'), 'label', 'what the file holds already is left alone');
  assert.equal(plainText(undefined, 'String'), undefined);
});
