import test from 'node:test';
import assert from 'node:assert/strict';
import { suggestionsFor } from './src/moduleCommands.js';
import { prefillBindings } from './src/commandMap.js';

const catalog = [{ class: 'Geometry.Solids.Box', outputs: [{ name: 'solid', type: 'Solid' }] }, { class: 'Geometry.Boolean.BooleanUnion', outputs: [{ name: 'solid', type: 'Solid' }] }];
const modules = [
  { name: 'shaft', class: 'Geometry.Solids.Box', bindings: {} }, { name: 'ringB', class: 'Geometry.Solids.Box', bindings: {} },
  { name: 'half', class: 'Geometry.Boolean.BooleanUnion', bindings: { target: 'shaft.solid', tool: 'ringB.solid' } }, { name: 'extra', class: 'Geometry.Solids.Box', bindings: {} },
];
const union = { class: 'Geometry.Boolean.BooleanUnion', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }] };

test('a solid that a later feature reads is marked consumed', () => {
  const solids = suggestionsFor(modules, catalog, []).filter(item => item.type === 'Solid');
  assert.deepEqual(solids.filter(item => item.consumed).map(item => item.text), ['shaft.solid', 'ringB.solid']);
});

test('a new feature is offered the solids that are not yet used first', () => {
  const solids = suggestionsFor(modules, catalog, []).filter(item => item.type === 'Solid');
  assert.deepEqual(prefillBindings(union, solids), { target: 'half.solid', tool: 'extra.solid' });   // the part so far is the target, the newer body the tool (item 40)
  const onlyUsed = solids.filter(item => item.consumed);
  assert.deepEqual(prefillBindings(union, onlyUsed), { target: 'shaft.solid', tool: 'ringB.solid' });   // nothing else: a used one is still offered
});

test('a plane taken from a solid\'s face only reads it: the solid is not consumed, so a following Extrude can merge into it', () => {
  const withPlane = [{ name: 'base', class: 'Geometry.Solids.Box', bindings: {} }, { name: 'face1', class: 'Geometry.Planes.PlaneFromFace', bindings: { solid: 'base.solid' } }];
  const cat = [...catalog, { class: 'Geometry.Planes.PlaneFromFace', outputs: [{ name: 'plane', type: 'Plane' }] }];
  const solids = suggestionsFor(withPlane, cat, []).filter(item => item.type === 'Solid');
  assert.deepEqual(solids.map(item => [item.text, Boolean(item.consumed)]), [['base.solid', false]]);
});

test('a sketch profile read by an Extrude is consumed, so the Cut after it takes the new sketch (pass 14)', () => {
  const cat = [{ class: 'Geometry.Sketches.Sketch', outputs: [{ name: 'profile', type: 'Profile' }, { name: 'plane', type: 'Plane' }] }, { class: 'Geometry.Solids.ExtrudeClosedProfile', outputs: [{ name: 'solid', type: 'Solid' }] }];
  const list = [{ name: 'sketch1', class: 'Geometry.Sketches.Sketch', bindings: {} }, { name: 'extrude1', class: 'Geometry.Solids.ExtrudeClosedProfile', bindings: { profile: 'sketch1.profile', plane: 'sketch1.plane' } }, { name: 'sketch2', class: 'Geometry.Sketches.Sketch', bindings: {} }];
  const found = suggestionsFor(list, cat, []).filter(item => item.type === 'Profile');
  assert.deepEqual(found.map(item => [item.text, Boolean(item.consumed)]), [['sketch1.profile', true], ['sketch2.profile', false]]);
  assert.equal(prefillBindings({ class: 'x', inputs: [{ name: 'profile', type: 'Profile', required: true }] }, found).profile, 'sketch2.profile');
});
