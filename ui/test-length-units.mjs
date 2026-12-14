import test from 'node:test';
import assert from 'node:assert/strict';
import { lengthMetres, lengthText, restateLength } from './src/moduleCommands.js';

test('a typed length is restated in the new document unit', () => {
  assert.equal(restateLength('40 mm', 'in'), '1.5748031 in');
  assert.equal(restateLength('1 in', 'mm'), '25.4 mm');
  assert.equal(restateLength('width * 2', 'mm'), 'width * 2');
  assert.equal(restateLength('12', 'mm'), '12');
});
test('dragging in the 3D view writes the length in the document unit', () => {
  assert.equal(lengthText(0.04, 'mm', 2), '40 mm');
  assert.equal(lengthText(0.0254, 'in', 3), '1 in');
  assert.equal(lengthMetres('40 mm'), 0.04);
  assert.equal(lengthMetres('-2 in'), -0.0508);
  assert.equal(lengthMetres('a + b'), null);
});
