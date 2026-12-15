import test from 'node:test';
import assert from 'node:assert/strict';
import { modulesPresent } from './src/moduleCommands.js';

// Pass 19: Edge flange guessed flange2, the preview of a Bent bracket cancelled a moment before, and failed with "No module named 'flange2'".
const source = 'module Geometry.SheetMetal.BaseFlange flange1; flange1.profile = sketch1.profile;';
test('a listed module that is gone from the draft is left out', () => {
  const modules = [{ name: 'sketch1' }, { name: 'flange1' }, { name: 'flange2' }];
  assert.deepEqual(modulesPresent(modules, source).map(row => row.name), ['sketch1', 'flange1']);
});
test('when all are there the same array comes back, and an empty source changes nothing', () => {
  const modules = [{ name: 'flange1' }];
  assert.equal(modulesPresent(modules, source), modules);
  assert.equal(modulesPresent(modules, ''), modules);
});

test('a mate line without a name of its own stays listed while its line is in the file', () => {
  const line = 'hinge crank.h1 in frame.h1 turn 60 deg;', rows = [{ name: 'crank' }, { name: 'crank_hinge', mate_line: line }];
  assert.equal(modulesPresent(rows, `module Bar crank;\n${line}`), rows);
  assert.deepEqual(modulesPresent(rows, 'module Bar crank;').map(row => row.name), ['crank']);
});
