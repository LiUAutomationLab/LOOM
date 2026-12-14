// Hands-on HP-07 (2026-12-08): a bare number in the Insert component offsets takes the document's unit, as every other value box does.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { placementWithUnits } from './src/placementUnits.js';

test('HP-07: offsets take the length unit, the rotation the angle unit', () => {
  assert.deepEqual(placementWithUnits({ dx: '200', dy: '', dz: ' -5 ', angle: '90' }, { units: 'mm', angles: 'deg' }), { dx: '200 mm', dz: '-5 mm', angle: '90 deg' });
  assert.deepEqual(placementWithUnits({ dx: '2' }, { units: 'in', angles: 'rad' }), { dx: '2 in' });
  assert.deepEqual(placementWithUnits({ dx: '2 m', angle: '1 rad' }, { units: 'mm' }), { dx: '2 m', angle: '1 rad' }, 'a typed unit is kept');
});

test('HP-07: the Insert panel sends the placement through it', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /insertOptions\.placement = placementWithUnits\(placement, \{ units, angles \}\)/);
});
