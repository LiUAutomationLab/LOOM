// Reference only (AS-016) and Not in parts list (AS-155): the part's menu, the Browser's own parts list and the faded look.
import test from 'node:test';
import assert from 'node:assert/strict';
import { componentRowItems } from './src/sceneContext.js';
import { assemblyTree, unlistedParts } from './src/assemblyTree.js';
import { filterPreviewOutputs } from './src/previewOutputs.js';

const part = (name, cls = 'Asm.Block') => ({ name, class: cls, bindings: {}, line: 1 });

test('the menu ticks and unticks, for every part selected with it', () => {
  const marks = { reference_only: ['wall'], not_in_parts_list: [] };
  const item = (name, names, id) => componentRowItems(part(name), { marks, names }).find(row => row.id === id);
  assert.equal(item('wall', [], 'reference').checked, true);
  assert.deepEqual(item('wall', [], 'reference').run.params, { names: ['wall'], reference: false });
  assert.deepEqual(item('jig', ['jig', 'base'], 'unlisted').run.params, { names: ['jig', 'base'], unlisted: true });
  assert.equal(item('jig', ['base'], 'unlisted').run.params.names.length, 1);      // right-click outside the selection: that part only
  assert.equal(componentRowItems(part('jig')).some(row => row.id === 'reference'), false);
});

test('one line in parts list, and the item numbers of the rows (TR-146, TR-025)', async () => {
  const items = marks => componentRowItems(part('panel'), { marks, names: [] });
  assert.deepEqual(items({}).find(row => row.id === 'one-line').run, { type: 'command', command: 'component.one_line', params: { names: ['panel'], oneLine: true } });
  assert.equal(items({ one_line_in_parts_list: ['panel'] }).find(row => row.id === 'one-line').checked, true);
  assert.equal(items({ not_in_parts_list: ['panel'] }).some(row => row.id === 'one-line'), false);
  const { itemTag } = await import('./src/itemNumbers.js');
  assert.deepEqual(itemTag({ panel: [2] }, part('panel')), { text: '2', title: 'Item 2 in the parts list' });
  assert.equal(itemTag({ frame: [1, 2, 3, 4] }, part('frame')).text, '1, 2, 3 …');
  assert.equal(itemTag({ hinge: [2] }, part('hinge', 'Geometry.Joints.RevoluteJoint')), null);
});

test('the Browser counts neither', () => {
  const source = 'MT Main { descriptor { role Assembly; reference_only ["wall"]; not_in_parts_list [\n "jig"\n ]; } steps { } }';
  assert.deepEqual(unlistedParts(source), ['wall', 'jig']);
  const list = assemblyTree([part('a'), part('wall'), part('jig', 'Asm.Jig')], source).partsList;
  assert.deepEqual(list.map(row => [row.part, row.count]), [['Block', 1]]);
});

test('a reference part is drawn faded', () => {
  const row = (id, more = {}) => ({ id, provenance: { producer_method_instance_id: 'make_output', output_port: id }, ...more });
  const wire = { meshes: [row('a'), row('wall', { reference_only: true })] };
  const shown = filterPreviewOutputs({ points: new Map(), segments: [], meshes: [{ id: 'a' }, { id: 'wall' }] }, wire);
  assert.deepEqual(shown.meshes.map(mesh => Boolean(mesh.ghost)), [false, true]);
});

test('the Components list has an order of its own (AS-019), and folders (AS-020)', async () => {
  const { inOwnOrder, layoutFeatures, orderAfterDrop } = await import('./src/browserFolders.js');
  const rows = ['a', 'b', 'c', 'd'].map(name => ({ module: { name, class: 'Asm.Block', bindings: {} } }));
  const names = list => list.map(row => row.module.name).join('');
  assert.equal(names(inOwnOrder(rows, [])), 'abcd');
  assert.equal(names(inOwnOrder(rows, ['c', 'a'])), 'cabd');
  assert.deepEqual(orderAfterDrop(['a', 'b', 'c'], 'c', 'before', 'a'), ['c', 'a', 'b']);
  assert.deepEqual(orderAfterDrop(['a', 'b', 'c'], 'a', 'after', 'c'), ['b', 'c', 'a']);
  const items = layoutFeatures(inOwnOrder(rows, ['c']).map(row => row.module), [{ name: 'Wheels', members: ['b', 'd'] }], { grouped: false });
  assert.deepEqual(items.map(item => item.type === 'folder' ? `${item.name}(${item.modules.map(m => m.name)})` : item.module.name), ['c', 'a', 'Wheels(b,d)']);
});
