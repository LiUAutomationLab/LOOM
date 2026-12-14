import test from 'node:test';
import assert from 'node:assert/strict';
import { prefillBindings } from './src/commandMap.js';

// Pass 16: Sweep's path is one of path | pathSolid (both optional), so it was never guessed.
const sweep = { class: 'Geometry.Solids.Sweep', inputs: [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'path', type: 'Curve' }, { name: 'pathSolid', type: 'Solid' }] };
const sketchOutputs = name => [{ text: `${name}.profile`, type: 'ClosedProfile' }, { text: `${name}.path`, type: 'Curve' }];

test('the path is the other sketch, not the profile\'s own', () => {
  const values = prefillBindings(sweep, [...sketchOutputs('sketch1'), ...sketchOutputs('sketch2')]);
  assert.equal(values.profile, 'sketch2.profile');
  assert.equal(values.path, 'sketch1.path');
});

test('with one sketch only there is no path to guess', () => {
  assert.equal(prefillBindings(sweep, sketchOutputs('sketch1')).path, undefined);
});

const loft = { class: 'Geometry.Solids.LoftSketches', inputs: [{ name: 'profiles', type: 'List<ClosedProfile>', required: true }] };
test('a loft starts with the unused profiles in drawing order', () => {
  const rows = [...sketchOutputs('sketch1'), ...sketchOutputs('sketch2'), ...sketchOutputs('sketch3').map(row => ({ ...row, consumed: true }))];
  assert.equal(prefillBindings(loft, rows).profiles, '[sketch1.profile, sketch2.profile]');
  assert.equal(prefillBindings(loft, sketchOutputs('sketch1')).profiles, undefined, 'one profile is not a loft');
});
