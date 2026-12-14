import assert from 'node:assert/strict';
import test from 'node:test';
import { builtHere } from './src/faceMakers.js';

const full = 'MT Part {\n  methodSignature {\n    output Point origin source algorithm.origin.point;\n    output Solid extrude1 source algorithm.fillet1.solid;\n  }\n}';
const rolled = full.replace('output Solid extrude1 source algorithm.fillet1.solid;', 'output Solid hole2 source algorithm.hole2.solid;');

test('a body is asked about only with the text that names its output', () => {
  assert.equal(builtHere('geometry_mt_outputs.extrude1', full), true);
  assert.equal(builtHere('geometry_mt_outputs.extrude1', rolled), false, 'a body of the full model, asked with the rolled-back text');
  assert.equal(builtHere('geometry_mt_outputs.hole2', rolled), true);
  assert.equal(builtHere('geometry_mt_outputs.hole2', full), false);
  assert.equal(builtHere('geometry_mt_outputs.extrude', full), false, 'a whole name, not a prefix');
});

test('other ids and texts without outputs are left to the server', () => {
  assert.equal(builtHere('instance:wheel#2', full), true);
  assert.equal(builtHere('geometry_mt_outputs.x', 'MT Part { }'), true);
});
