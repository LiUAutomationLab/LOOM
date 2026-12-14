import assert from 'node:assert/strict';
import test from 'node:test';
import { filterCommands, readRecents, rememberRecent, suggestCommands } from './src/commandSearch.js';

const commands = [
  { id: 'edit:fillet1', label: 'Edit fillet1', group: 'Feature · FilletEdges', keywords: 'modify module feature history Fillet Edges' },
  { id: 'edit:shape', label: 'Edit sketch shape', group: 'Sketch · Sketch', keywords: 'modify module feature history Sketch' },
  { id: 'insert:Extrude', label: 'Insert ExtrudeClosedProfile', group: 'Insert', keywords: 'add module feature' },
  { id: 'param:width', label: 'Parameter width = 40 mm', group: 'Parameters', keywords: 'dimension value' },
  { id: 'fit', label: 'Fit view', group: '3D view', keywords: 'camera zoom all' },
];
const memory = () => { const data = {}; return { getItem: key => data[key] ?? null, setItem: (key, value) => { data[key] = value; } }; };

test('a feature is found by its class words, a sketch by its name', () => {
  assert.equal(filterCommands(commands, 'edges')[0].id, 'edit:fillet1');
  assert.equal(filterCommands(commands, 'sketch')[0].id, 'edit:shape');
});

test('a slip in spelling still finds the command', () => {
  assert.deepEqual(filterCommands(commands, 'filet'), []);
  assert.equal(suggestCommands(commands, 'filet')[0].id, 'edit:fillet1');
  assert.equal(suggestCommands(commands, 'extrde')[0].id, 'insert:Extrude');
  assert.deepEqual(suggestCommands(commands, 'zzzzzz'), []);
  assert.deepEqual(suggestCommands(commands, 'ab'), []);
});

test('recent commands lead an empty search and lift a matching one', () => {
  const store = memory();
  assert.deepEqual(readRecents(store), []);
  rememberRecent(store, 'fit'); rememberRecent(store, 'param:width'); rememberRecent(store, 'fit'); rememberRecent(store, 'raw');
  assert.deepEqual(readRecents(store), ['fit', 'param:width']);
  const empty = filterCommands(commands, '', 50, readRecents(store));
  assert.deepEqual(empty.slice(0, 2).map(c => c.id), ['fit', 'param:width']);
  assert.ok(empty[0].recent && !empty[2].recent);
  // "module" matches three commands equally; the one used lately comes first
  assert.equal(filterCommands(commands, 'feature', 50, ['param:width', 'edit:shape'])[0].id, 'edit:shape');
});

test('a broken or missing store is only no memory', () => {
  assert.deepEqual(readRecents({ getItem: () => '{not json' }), []);
  assert.deepEqual(readRecents(undefined), []);
  assert.doesNotThrow(() => rememberRecent({ getItem: () => null, setItem: () => { throw new Error('full'); } }, 'fit'));
});

test('a whole-word match ranks above a longer word that only starts with it', () => {
  const rows = [{ id: 'open:a', label: 'Open TableTop', group: 'Furniture' }, { id: 'open:b', label: 'Open Table', group: 'Table' }];
  assert.deepEqual(filterCommands(rows, 'table').map(row => row.label), ['Open Table', 'Open TableTop']);
});
