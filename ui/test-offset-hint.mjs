import test from 'node:test';
import assert from 'node:assert/strict';
import { flipSign, offsetHint } from './src/offsetHint.js';

test('Offset plane says which way a distance goes on the built-in planes', () => {
  assert.match(offsetHint('Origin.XZ', '110 mm'), /110 mm moves the plane toward -Y/);
  assert.match(offsetHint('Origin.XZ', '-110 mm'), /toward \+Y/);
  assert.match(offsetHint('origin.xy', '5'), /toward \+Z/);
  assert.match(offsetHint('Origin.YZ', 'inputs.gap'), /positive distance moves the plane toward \+X/);
  assert.match(offsetHint('midPlane.plane', '5 mm'), /along the chosen plane/);
});

test('Flip turns a distance round, and turning it twice gives it back', () => {
  assert.equal(flipSign('110 mm'), '-110 mm');
  assert.equal(flipSign('-110 mm'), '110 mm');
  assert.equal(flipSign(''), '-');
  assert.equal(flipSign('inputs.gap'), '-inputs.gap');
  assert.equal(flipSign('a + b'), '-(a + b)');
  assert.equal(flipSign(flipSign('a + b')), 'a + b');
});
