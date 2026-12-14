import assert from 'node:assert/strict';
import test from 'node:test';
import { preselectBindings } from './src/preselect.js';

const extrude = { class: 'Geometry.Solids.ExtrudeClosedProfile', inputs: [{ name: 'profile', type: 'Profile', required: true }, { name: 'plane', type: 'Plane', required: true }, { name: 'distance', type: 'Length', required: true }] };
const fillet = { class: 'Geometry.Operations.FilletEdges', inputs: [{ name: 'solid', type: 'Solid', required: true }, { name: 'radius', type: 'Length', required: true }] };
const boolean = { class: 'Geometry.Boolean.BooleanDifference', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }] };
const suggestions = [
  { text: 'sketch1.profile', type: 'Profile' }, { text: 'sketch1.plane', type: 'Plane' },
  { text: 'sketch2.profile', type: 'Profile' }, { text: 'sketch2.plane', type: 'Plane' },
  { text: 'base.solid', type: 'Solid' }, { text: 'boss.solid', type: 'Solid' }, { text: 'Origin.XY', type: 'Plane' }, { text: 'inputs.height', type: 'Length' },
];

test('a selected sketch gives its profile and its own plane, not the newest ones', () => {
  assert.deepEqual(preselectBindings(extrude, ['sketch1'], suggestions), { profile: 'sketch1.profile', plane: 'sketch1.plane' });
  assert.deepEqual(preselectBindings(extrude, ['sketch2'], suggestions), { profile: 'sketch2.profile', plane: 'sketch2.plane' });
});

test('a selected body gives its solid; two bodies give a boolean its target then its tool', () => {
  assert.deepEqual(preselectBindings(fillet, ['boss'], suggestions), { solid: 'boss.solid' });
  assert.deepEqual(preselectBindings(boolean, ['base', 'boss'], suggestions), { target: 'base.solid', tool: 'boss.solid' });
  assert.deepEqual(preselectBindings(boolean, ['boss', 'base'], suggestions), { target: 'boss.solid', tool: 'base.solid' });
});

test('a selection that does not fit the command fills nothing, and extra selections are ignored', () => {
  assert.deepEqual(preselectBindings(extrude, ['base'], suggestions), {});                         // a solid is no profile
  assert.deepEqual(preselectBindings(fillet, ['sketch1'], suggestions), {});
  assert.deepEqual(preselectBindings(fillet, ['base', 'boss'], suggestions), { solid: 'base.solid' });   // one solid input: the first selected
  assert.deepEqual(preselectBindings(extrude, [], suggestions), {});
  assert.deepEqual(preselectBindings(extrude, ['nothing'], suggestions), {});
  assert.deepEqual(preselectBindings({ class: 'x', inputs: [] }, ['sketch1'], suggestions), {});
  assert.deepEqual(preselectBindings(null, ['sketch1'], suggestions), {});
});

test('a sketch selected twice counts once, and typed parameters are never bound by a selection', () => {
  assert.deepEqual(preselectBindings(extrude, ['sketch2', 'sketch2'], suggestions), { profile: 'sketch2.profile', plane: 'sketch2.plane' });
  assert.equal(Object.values(preselectBindings(extrude, ['sketch2'], suggestions)).some(text => text.startsWith('inputs.')), false);
});
