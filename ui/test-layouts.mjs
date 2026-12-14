import assert from 'node:assert/strict';
import test from 'node:test';
import { DEFAULT_LAYOUT, LAYOUT_KEYS, applyLayout, assignLayout, deleteLayout, layoutForSpace, readAssignments, readLayouts, renameLayout, saveLayout, snapshot } from './src/layouts.js';

const memory = (start = {}) => { const data = { ...start }; return { data, getItem: key => data[key] ?? null, setItem: (key, value) => { data[key] = String(value); }, removeItem: key => { delete data[key]; } }; };
const defaults = { 'layout.statusBar': true, 'layout.nav.position': 'centre', 'layout.panelSide': 'right', 'appearance.theme': 'system' };

test('a snapshot has the layout keys that are set and the layout settings only', () => {
  const storage = memory({ 'mt-browser-width': '300', 'mt-dock-hidden': '1', 'mt-sketch-snap': 'x', unrelated: '1' });
  const shot = snapshot(storage, { 'layout.statusBar': false, 'appearance.theme': 'dark', 'layout.nav.position': 'left' });
  assert.deepEqual(shot.keys, { 'mt-browser-width': '300', 'mt-dock-hidden': '1' });
  assert.deepEqual(shot.settings, { 'layout.statusBar': false, 'layout.nav.position': 'left' });
});

test('save, replace by name, rename, delete', () => {
  const storage = memory({ 'mt-browser-width': '300' });
  let list = saveLayout(storage, '  Wide view ', { 'layout.statusBar': false });
  assert.equal(list.length, 1); assert.equal(list[0].name, 'Wide view');
  storage.setItem('mt-browser-width', '420');
  list = saveLayout(storage, 'wide VIEW', { 'layout.statusBar': true });          // the same name replaces
  assert.equal(list.length, 1); assert.equal(list[0].snapshot.keys['mt-browser-width'], '420'); assert.equal(list[0].snapshot.settings['layout.statusBar'], true);
  list = saveLayout(storage, 'Review', {});
  assert.deepEqual(list.map(item => item.name), ['Review', 'wide VIEW']);
  assert.throws(() => renameLayout(storage, list[0].id, 'WIDE view'), /already exists/);
  list = renameLayout(storage, list[0].id, 'Code focus');
  assert.deepEqual(readLayouts(storage).map(item => item.name), ['Code focus', 'wide VIEW']);
  list = deleteLayout(storage, list[0].id);
  assert.deepEqual(readLayouts(storage).map(item => item.name), ['wide VIEW']);
  assert.throws(() => saveLayout(storage, '   ', {}), /name/);
});

test('applying writes its keys, clears the others and returns the settings with the rest at their defaults', () => {
  const storage = memory({ 'mt-browser-width': '300', 'mt-dock-width': '500', 'mt-browser-free': '1', 'mt-sketch-snap': 'keep' });
  const layout = { snapshot: { keys: { 'mt-browser-width': '210' }, settings: { 'layout.statusBar': false } } };
  const next = applyLayout(storage, layout, { 'layout.nav.position': 'left', 'layout.statusBar': true, 'appearance.theme': 'dark' }, defaults);
  assert.equal(storage.data['mt-browser-width'], '210');
  assert.ok(!('mt-dock-width' in storage.data) && !('mt-browser-free' in storage.data));       // not in the layout: back to the default
  assert.equal(storage.data['mt-sketch-snap'], 'keep');                                        // not a layout key: untouched
  assert.deepEqual(next, { 'layout.nav.position': 'centre', 'layout.statusBar': false, 'layout.panelSide': 'right', 'appearance.theme': 'dark' });
});

test('the default layout clears everything, and a damaged layout list is no layouts', () => {
  const storage = memory(Object.fromEntries(LAYOUT_KEYS.map(key => [key, '1'])));
  applyLayout(storage, DEFAULT_LAYOUT, {}, defaults);
  assert.deepEqual(Object.keys(storage.data), []);
  assert.deepEqual(readLayouts(memory({ 'mt-studio.layouts.v1': '{nope' })), []);
  const bad = memory({ 'mt-studio.layouts.v1': JSON.stringify([{ id: 'a', name: 'x', snapshot: { keys: { evil: 'x', 'mt-dock-width': '300' }, settings: { 'appearance.theme': 'dark', 'layout.statusBar': false } } }, 5, { name: 'no id' }]) });
  const [only, ...rest] = readLayouts(bad);
  assert.equal(rest.length, 0);
  assert.deepEqual(only.snapshot, { keys: { 'mt-dock-width': '300' }, settings: { 'layout.statusBar': false } });   // only layout keys and layout.* settings are kept
});

test('a layout tied to a workspace is found when that workspace opens, and a deleted layout unties it', () => {
  const storage = memory({ 'mt-browser-width': '300' });
  const [layout] = saveLayout(storage, 'Code focus', {});
  assert.equal(layoutForSpace(storage, 'documents'), null);
  assignLayout(storage, 'documents', layout.id); assignLayout(storage, 'design', 'default');
  assert.equal(layoutForSpace(storage, 'documents').name, 'Code focus');
  assert.equal(layoutForSpace(storage, 'design'), DEFAULT_LAYOUT);
  assert.deepEqual(readAssignments(storage), { documents: layout.id, design: 'default' });
  deleteLayout(storage, layout.id);
  assert.equal(layoutForSpace(storage, 'documents'), null);
  assert.deepEqual(readAssignments(storage), { design: 'default' });
  assignLayout(storage, 'design', null);
  assert.deepEqual(readAssignments(storage), {});
  assert.deepEqual(readAssignments(memory({ 'mt-studio.layout-assign.v1': '[1,2]' })), {});
  assert.deepEqual(readAssignments(memory({ 'mt-studio.layout-assign.v1': JSON.stringify({ Design: 'x', ok: 5, fine: 'y' }) })), { fine: 'y' });
});
