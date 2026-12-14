import assert from 'node:assert/strict';
import test from 'node:test';
import { pluginCommandValues, pluginTabs, pluginTabsFor } from './src/pluginRibbon.js';
import { fileLayoutKey, fileLayoutStep } from './src/fileLayout.js';
import { padMove } from './src/mouseMapping.js';
import { PAGES, SETTINGS, searchSettings } from './src/settings.js';

const RIBBON = [{ plugin: 'mt.brackets', plugin_name: 'Brackets', id: 'plugin_brackets_brackets', label: 'Brackets', workspace: 'design', panel: 'Create',
  buttons: [{ label: 'L bracket', class: 'Plugins.Brackets.LBracket', icon: 'CornerDownRight', tip: 'An L bracket' },
    { label: 'Bracket pair', command: 'plugin.brackets.bracket-pair', icon: 'Copy', inputs: [{ name: 'name', default: 'bracket' }, { name: 'span', default: '200 mm' }, { name: 'leg', default: '' }], description: 'Two brackets' }] }];

test('3A: a plugin tab sits in its own workspace, marked with its plugin, its buttons insert a class or ask for a command', () => {
  const [tab] = pluginTabs(RIBBON, [{ class: 'Plugins.Brackets.LBracket', name: 'LBracket' }]);
  assert.equal(tab.plugin, 'Brackets');
  assert.equal(tab.panels[0].plugin, 'Brackets', 'the panel says where it came from');
  const [insert, pair] = tab.panels[0].commands;
  assert.equal(insert.entry.class, 'Plugins.Brackets.LBracket');
  assert.equal(insert.planned, false);
  assert.equal(pair.pluginCommand, 'plugin.brackets.bracket-pair');
  assert.deepEqual(pair.inputs.map(item => item.name), ['name', 'span', 'leg']);
  assert.deepEqual(pluginTabsFor([tab], 'design').map(item => item.id), ['plugin_brackets_brackets']);
  assert.deepEqual(pluginTabsFor([tab], 'review'), [], 'not in another workspace');
});

test('a class button waits (disabled) until the catalog has the class, and a bad listing gives no tabs', () => {
  const [tab] = pluginTabs(RIBBON, []);
  assert.equal(tab.panels[0].commands[0].planned, true);
  assert.deepEqual(pluginTabs(null), []);
  assert.deepEqual(pluginTabs([{ id: 3 }, { id: 'x' }]), []);
});

test('a plugin command runs with what was typed, else the defaults; empty inputs are left out', () => {
  const inputs = RIBBON[0].buttons[1].inputs;
  assert.deepEqual(pluginCommandValues(inputs, {}), { name: 'bracket', span: '200 mm' });
  assert.deepEqual(pluginCommandValues(inputs, { span: ' 0.4 m ', leg: '50 mm' }), { name: 'bracket', span: '0.4 m', leg: '50 mm' });
});

test('6A: a file with its own layout asks once, Always applies it, Never ignores it; the key ignores key order', () => {
  const layout = { name: 'Drawing review', snapshot: { keys: { 'mt-dock-width': '420' }, settings: { 'layout.a': 1 } } };
  const key = fileLayoutKey('User Library/P/A.mt', layout);
  assert.equal(key, fileLayoutKey('User Library/P/A.mt', { name: 'Drawing review', snapshot: { settings: { 'layout.a': 1 }, keys: { 'mt-dock-width': '420' } } }));
  assert.notEqual(key, fileLayoutKey('User Library/P/B.mt', layout), 'per file');
  assert.equal(fileLayoutKey('User Library/P/A.mt', null), '');
  assert.equal(fileLayoutStep('ask', key, new Set()), 'ask');
  assert.equal(fileLayoutStep('always', key, new Set()), 'apply');
  assert.equal(fileLayoutStep('never', key, new Set()), 'none');
  assert.equal(fileLayoutStep('ask', key, new Set([key])), 'none', 'answered: not asked again');
  assert.equal(fileLayoutStep('ask', '', new Set()), 'none');
});

test('5: the gesture pad moves its cube as the 3D view would, within the pad', () => {
  const start = { yaw: 0, pitch: 0, x: 0, y: 0, scale: 1 };
  assert.ok(padMove(start, 'orbit', 50, 0).yaw > 0);
  assert.equal(padMove(start, 'orbit', 0, -1000).pitch, 89, 'never past straight up');
  assert.deepEqual(padMove(start, 'pan', 500, -10), { ...start, x: 90, y: -10 });
  assert.ok(padMove(start, 'zoom', 0, -40).scale > 1, 'drag up comes closer');
  assert.ok(padMove(start, 'zoom', 0, 40).scale < 1);
  assert.equal(padMove(start, 'none', 50, 50), start);
});

test('1A and 4: Plugins and Outside agents are pages of Extend, with no profile settings of their own; the file layout setting is on Layout', () => {
  const extend = PAGES.filter(page => page.group === 'Extend').map(page => page.id);
  assert.deepEqual(extend, ['assistant', 'plugins', 'outside']);
  assert.equal(SETTINGS.filter(row => row.page === 'plugins' || row.page === 'outside').length, 0);
  const row = SETTINGS.find(item => item.id === 'filelayout.use');
  assert.equal(row.page, 'layout');
  assert.equal(row.default, 'ask');
  assert.ok(searchSettings('own layout').some(item => item.id === 'filelayout.use'));
});
