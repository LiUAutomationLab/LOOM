import test from 'node:test';
import assert from 'node:assert/strict';
import { materialExpression, moveDirectedPick, parseDirectedPicks } from './src/moduleCommands.js';

test('material names are string values, including spaces and embedded quotes', () => {
  assert.equal(materialExpression('Nylon'), '"Nylon"');
  assert.equal(materialExpression(' Stainless Steel '), '"Stainless Steel"');
  assert.equal(JSON.parse(materialExpression('Custom "A"')), 'Custom "A"');
  assert.equal(materialExpression('"Nylon"'), '"Nylon"');
  assert.equal(materialExpression(''), '');
  assert.equal(materialExpression('inputs.material', 'inputs.material'), 'inputs.material');
  assert.equal(materialExpression('Nylon', 'inputs.material'), '"Nylon"');
});

test('precise hole placement preserves normals and every other hole', () => {
  const original = '[Pick(20 mm, 10 mm, 3 mm, 0, 0, 1), Pick(40 mm, 10 mm, 3 mm, 0, 0, 1)]';
  const moved = parseDirectedPicks(moveDirectedPick(original, 0, 0, 0.025));
  assert.deepEqual(moved, [
    { point: [0.025, 0.01, 0.003], direction: [0, 0, 1] },
    { point: [0.04, 0.01, 0.003], direction: [0, 0, 1] },
  ]);
  assert.equal(moveDirectedPick('other.points', 0, 0, 1), null);
  assert.equal(moveDirectedPick(original, 2, 0, 1), null);
  assert.equal(moveDirectedPick(original, 0, 3, 1), null);
  assert.equal(moveDirectedPick(original, 0, 0, NaN), null);
});
