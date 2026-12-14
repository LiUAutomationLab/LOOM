import assert from 'node:assert/strict';
import test from 'node:test';
import { filterBodies, filterModules, filterParameters, filterSummary, matchesQuery, toggleAllBodies } from './src/browserFilter.js';

const modules = [
  { name: 'cupHollow', class: 'Geometry.Boolean.BooleanDifference' }, { name: 'legs', class: 'Geometry.Assembly.SupportColumns' },
  { name: 'box1', class: 'Geometry.Solids.Box' }, { name: 'topWood', class: 'Geometry.Operations.AssignMaterial' },
];

test('every word must appear, in any order, ignoring case', () => {
  assert.equal(matchesQuery('cupHollow', 'CUPH'), true);
  assert.equal(matchesQuery('cupHollow BooleanDifference', 'bool hollow'), true);
  assert.equal(matchesQuery('cupHollow', 'cup legs'), false);
  assert.equal(matchesQuery('anything', '   '), true);
  assert.equal(matchesQuery(undefined, 'x'), false);
});

test('a module is found by its name or by its class', () => {
  assert.deepEqual(filterModules(modules, { query: 'hollow' }).map(m => m.name), ['cupHollow']);
  assert.deepEqual(filterModules(modules, { query: 'solids' }).map(m => m.name), ['box1']);
  assert.equal(filterModules(modules, { query: '' }).length, 4);
});

test('a module is found by what is written inside it: an input name or its value', () => {
  const written = [{ name: 'box1', class: 'Geometry.Solids.Box', bindings: { corner: 'boxCorner.point', sizeX: '0.2 m' } }, { name: 'legs', class: 'Geometry.Assembly.SupportColumns', bindings: { radius: 'inputs.legRadius' } }];
  assert.deepEqual(filterModules(written, { query: 'boxCorner' }).map(m => m.name), ['box1']);
  assert.deepEqual(filterModules(written, { query: '0.2 m' }).map(m => m.name), ['box1']);
  assert.deepEqual(filterModules(written, { query: 'legradius' }).map(m => m.name), ['legs']);
  assert.deepEqual(filterModules(written, { query: 'sizeX 0.5' }).map(m => m.name), []);
});

test('only problems keeps the modules the evaluation marked, and combines with a search', () => {
  const problems = new Map([['legs', { level: 'failed' }], ['box1', { level: 'warning' }]]);
  assert.deepEqual(filterModules(modules, { onlyProblems: true, problems }).map(m => m.name), ['legs', 'box1']);
  assert.deepEqual(filterModules(modules, { onlyProblems: true, problems, query: 'box' }).map(m => m.name), ['box1']);
  assert.deepEqual(filterModules(modules, { onlyProblems: true, problems: new Map() }), []);
});

test('bodies are found by name or material, parameters by name', () => {
  assert.deepEqual(filterBodies([{ label: 'top', material: 'Oak' }, { label: 'cup', material: 'Glass' }], 'oak').map(b => b.label), ['top']);
  assert.deepEqual(filterParameters([{ name: 'tableLength' }, { name: 'legHeight' }], 'leg').map(p => p.name), ['legHeight']);
});

test('one click on the eye hides everything, or shows everything when any body is hidden', () => {
  assert.deepEqual(toggleAllBodies([{ key: 'a', visible: true }, { key: 'b', visible: true }]), { show: false, changes: ['a', 'b'] });
  assert.deepEqual(toggleAllBodies([{ key: 'a', visible: true }, { key: 'b', visible: false }]), { show: true, changes: ['b'] });
  assert.deepEqual(toggleAllBodies([]), { show: false, changes: [] });
  assert.equal(filterSummary(2, 14), 'Showing 2 of 14');
});
