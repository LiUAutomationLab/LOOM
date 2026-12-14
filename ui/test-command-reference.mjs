import assert from 'node:assert/strict';
import test from 'node:test';
import { buildReference, filterReference } from './src/commandReference.js';

const catalog = [
  { class: 'Geometry.Solids.ExtrudeClosedProfile', name: 'ExtrudeClosedProfile', group: 'Solids', summary: 'Grow a profile.', inputs: [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'distance', type: 'Length', default: '1 m' }, { name: 'operation', type: 'String', default: '"new"' }], outputs: [{ name: 'solid', type: 'Solid' }] },
  { class: 'Geometry.Operations.FilletEdges', name: 'FilletEdges', group: 'Operations', summary: 'Round edges.', inputs: [{ name: 'radius', type: 'Length', required: true }] },
];
const commands = [{ id: 'module.insert', summary: 'Add a module instance', params: 'class; name?; bindings?: {input: expression}; after?: module' }, { id: 'commands.list', summary: 'List every command', params: '' }];

test('the reference lists features with typed values and studio commands with their parameters', () => {
  const rows = buildReference({ commands, catalog, keys: { 'Geometry.Solids.ExtrudeClosedProfile': 'E' } });
  assert.equal(rows.length, 4);
  assert.deepEqual(rows[0].values, ['profile*: ClosedProfile', 'distance: Length = 1 m', 'operation: String = new']);
  assert.equal(rows[0].key, 'E'); assert.deepEqual(rows[0].outputs, ['solid: Solid']);
  assert.deepEqual(rows[2].values, ['class', 'name?', 'bindings?: {input: expression}', 'after?: module']);
  assert.deepEqual(rows[3].values, []);
});

test('searching matches names, summaries and values; names rank first; kind narrows', () => {
  const rows = buildReference({ commands, catalog });
  assert.deepEqual(filterReference(rows, 'fillet').map(row => row.name), ['FilletEdges']);
  assert.deepEqual(filterReference(rows, 'radius').map(row => row.name), ['FilletEdges']);
  assert.deepEqual(filterReference(rows, 'length distance').map(row => row.name), ['ExtrudeClosedProfile']);
  assert.deepEqual(filterReference(rows, 'insert', 'Studio').map(row => row.name), ['module.insert']);
  assert.deepEqual(filterReference(rows, 'insert', 'Feature'), []);
  assert.equal(filterReference(rows, '').length, 4);
  assert.deepEqual(filterReference(rows, 'zzz'), []);
  assert.equal(filterReference(rows, 'edges round')[0].name, 'FilletEdges');
});
