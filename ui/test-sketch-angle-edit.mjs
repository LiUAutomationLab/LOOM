import assert from 'node:assert/strict';
import test from 'node:test';
import { angleEditText as _angleEditText, editAngle as _editAngle, drivingAngle as _drivingAngle } from './src/sketch/sketchModel.js';
import { markMenuItems as _markMenuItems } from './src/sketch/sketchDimKinds.js';
import { readFileSync } from 'node:fs';
// Audit SK-011 (2026-12-08): an angle dimension could not be edited (double-click, Edit value) or made driving again.
test('an angle dimension edits in place, and shared steps follow', () => {
  const model = { items: [{ t: 'dim', kind: 'anglepts', a: 'p', b: 'o', c: 'q', value: '@0' }, { t: 'dim', kind: 'anglepts', a: 'q', b: 'o', c: 'r', value: '@0' }, { t: 'dim', kind: 'angle', a: 'L1', b: 'L2', value: '30' }], angles: ['inputs.step'], dims: [] };
  assert.equal(_angleEditText(model, model.items[0]), 'inputs.step');
  assert.equal(_angleEditText(model, model.items[2]), '30');
  const plain = _editAngle(model, 2, '45');
  assert.equal(plain.items[2].value, '45');
  const shared = _editAngle(model, 0, 'inputs.other');
  assert.equal(shared.items[0].value, shared.items[1].value);
  assert.equal(shared.angles[Number(shared.items[0].value.slice(1))], 'inputs.other');
  assert.ok(_markMenuItems(model, 2).some(row => row.id === 'mark-edit'), 'Edit value is offered for an angle');
});
test('a reference angle made driving holds what it measured', () => {
  const model = { items: [{ t: 'dim', kind: 'angle', a: 'L1', b: 'L2', driven: true }], angles: [], dims: [] };
  const next = _drivingAngle(model, 0, 37.5);
  assert.equal(next.items.length, 1);
  assert.equal(next.items[0].driven, undefined);
  assert.equal(next.items[0].value, '37.5');
  assert.equal(next.items[0].a, 'L1');
});

test('the editor opens angle marks and edits chamfer/offset by their own kind', () => {
  const source = readFileSync(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
  assert.match(source, /setPrompt\(\{ angleEdit: glyph\.angle/);
  assert.match(source, /kind: glyph\.dimKind \|\| 'radius'/);
  assert.doesNotMatch(source, /Make an angle driving by clicking its lines again/);
});
