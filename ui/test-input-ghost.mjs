import assert from 'node:assert/strict';
import test from 'node:test';
import { ghostInputs, ghostKey } from './src/inputGhost.js';

test('a surface, a profile list and a curve are shown faded; solids and plain values are not', () => {
  const rows = [{ name: 'surface', type: 'Surface' }, { name: 'profiles', type: 'List<ClosedProfile>' }, { name: 'path', type: 'Curve' },
    { name: 'solid', type: 'Solid' }, { name: 'length', type: 'Length' }];
  const values = { surface: 'sheet.surface', profiles: '[r1.profile, r2.profile, r1.profile]', path: 'sketch1.path', solid: 'box1.solid', length: '20 mm' };
  const items = ghostInputs(rows, values);
  assert.deepEqual(items, [{ reference: 'sheet.surface', type: 'Surface' }, { reference: 'r1.profile', type: 'ClosedProfile' },
    { reference: 'r2.profile', type: 'ClosedProfile' }, { reference: 'sketch1.path', type: 'Curve' }]);
  assert.equal(ghostKey(items), 'Surface:sheet.surface|ClosedProfile:r1.profile|ClosedProfile:r2.profile|Curve:sketch1.path');
});

test('an empty, half-typed or expression value shows nothing', () => {
  const rows = [{ name: 'curve', type: 'Curve' }];
  for (const text of ['', 'sketch1', 'sketch1.paths[0]', '[p1.point, ']) assert.deepEqual(ghostInputs(rows, { curve: text }), []);
});
