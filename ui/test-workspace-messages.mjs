import assert from 'node:assert/strict';
import test from 'node:test';
import { friendlyWarning } from './src/workspaceMessages.js';

test('one missing input is named without the internal path', () => {
  assert.equal(friendlyWarning('Unresolved inputs: make_output.left: unresolved value input (required binding)'),
    'This block needs an input before it can show a result: left. It is meant to be used inside a model, which supplies them.');
});

test('several missing inputs are listed once each', () => {
  const text = friendlyWarning('Unresolved inputs: a.points: unresolved value input; b.points: unresolved value input; a.count: unresolved value input');
  assert.match(text, /needs inputs before it can show a result: points, count\./);
});

test('other messages pass through unchanged', () => {
  assert.equal(friendlyWarning('Polygon/extrusion unsupported'), 'Polygon/extrusion unsupported');
  assert.equal(friendlyWarning(undefined), undefined);
});
