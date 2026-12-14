// Every Browser row kind has a right-click menu: section headings, parameters, named views, origin rows (modules and bodies have their own).
import assert from 'node:assert/strict';
import test from 'node:test';
import { featureLinkItems, folderMenu, originMenu, parameterMenu, sectionMenu, viewMenu } from './src/browserRowMenus.js';

const ids = items => items.filter(item => !item.rule).map(item => item.id);

test('a section heading expands, collapses and offers its own actions', () => {
  assert.deepEqual(ids(sectionMenu('features', { open: { features: true } })), ['toggle', 'expand-all', 'collapse-all']);
  assert.equal(sectionMenu('features', { open: { features: true } })[0].label, 'Collapse');
  assert.equal(sectionMenu('features', { open: {} })[0].label, 'Expand');
  assert.ok(ids(sectionMenu('views')).includes('save-view'));
  assert.ok(ids(sectionMenu('parameters', { hasModel: true })).includes('manage'));
  assert.ok(!ids(sectionMenu('parameters', { hasModel: false })).includes('manage'));
  const bodies = sectionMenu('bodies', { bodies: [{ visible: true }, { visible: false }] });
  assert.ok(ids(bodies).includes('show-all') && ids(bodies).includes('hide-all'));
  assert.equal(bodies.find(item => item.id === 'show-all').disabled, false);
  assert.equal(sectionMenu('bodies', { bodies: [{ visible: true }] }).find(item => item.id === 'show-all').disabled, true);
  assert.equal(sectionMenu('doc', { open: {} }).find(item => item.id === 'collapse-all').disabled, true);
});

test('parameters, named views and origin rows have menus', () => {
  assert.deepEqual(ids(parameterMenu({ name: 'tableLength', default: '1.6 m' })), ['edit', 'copy-name', 'copy-value']);
  assert.equal(parameterMenu({ name: 'w', default: '2 mm' })[2].arg, '2 mm');
  assert.deepEqual(ids(viewMenu({ id: 'front', label: 'Front' })), ['go']);
  assert.deepEqual(ids(viewMenu({ name: 'mine' }, { saved: true })), ['go', 'rename', 'delete']);
  assert.ok(viewMenu({ name: 'mine' }, { saved: true }).find(item => item.id === 'delete').danger);
  assert.deepEqual(ids(originMenu({ kind: 'plane', label: 'XY', title: 'Plane XY (top)', on: false })), ['sketch', 'look', 'select', 'toggle']);
  assert.deepEqual(ids(originMenu({ kind: 'axis', label: 'X', title: 'X axis', on: true })), ['toggle']);
  assert.match(originMenu({ kind: 'point', label: 'O', title: 'Origin point', on: true })[0].label, /^Hide/);
});

test('every item names an action the Browser runs', () => {
  const known = new Set(['toggleSection', 'expandAll', 'collapseAll', 'designProperties', 'manageParameters', 'saveView', 'presetView', 'savedView', 'renameView',
    'deleteView', 'originAll', 'toggleOrigin', 'sketchOn', 'lookAtPlane', 'selectPlane', 'bodiesAll', 'copyText', 'historyPlay']);
  const all = [...['doc', 'parameters', 'views', 'origin', 'reference', 'bodies', 'features'].flatMap(key => sectionMenu(key, { hasModel: true, bodies: [{ visible: true }] })),
    ...parameterMenu({ name: 'a' }), ...viewMenu({ id: 'top' }), ...viewMenu({ name: 'v' }, { saved: true }),
    ...originMenu({ kind: 'plane', label: 'XZ', title: 'Plane XZ', on: true }), ...originMenu({ kind: 'axis', label: 'Y', title: 'Y axis', on: false })];
  for (const item of all.filter(row => !row.rule)) assert.ok(known.has(item.do), `${item.id}: ${item.do}`);
});

test('a folder head collapses, renames and deletes; a feature menu offers folders and dependents', () => {
  assert.deepEqual(ids(folderMenu({ name: 'Wing' }, { open: true })), ['toggle', 'rename', 'delete']);
  assert.equal(folderMenu({ name: 'Wing' }, { open: false })[0].label, 'Expand');
  assert.equal(folderMenu({ name: 'Wing' }).at(-1).danger, true);
  const items = featureLinkItems({ name: 'a' }, { names: ['a', 'b'], inFolder: 'Wing', feeds: 2, reads: 0 });
  assert.deepEqual(ids(items), ['folder-new', 'folder-out', 'show-feeds', 'show-reads']);
  assert.match(items[0].label, /Group 2 features/);
  assert.deepEqual(items[0].run.names, ['a', 'b']);
  assert.equal(items.find(item => item.id === 'show-feeds').disabled, false);
  assert.equal(items.find(item => item.id === 'show-reads').disabled, true, 'nothing to show when it reads nothing');
  assert.deepEqual(ids(featureLinkItems({ name: 'a' })), ['folder-new', 'show-feeds', 'show-reads']);
});
