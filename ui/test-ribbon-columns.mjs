// A ribbon panel shows at most RIBBON_COLUMNS columns; the rest are in its drop-down, and a command in use stays in sight.
import assert from 'node:assert/strict';
import test from 'node:test';
import { COMMAND_TABS } from './src/commandMap.js';
import { RIBBON_COLUMNS, groupCommands, visibleItems } from './src/ribbonMenu.js';

const items = n => groupCommands(Array.from({ length: n }, (_, i) => ({ label: `c${i}` })));

test('a panel is cut to the column limit, a stacked one to two rows of it', () => {
  assert.equal(RIBBON_COLUMNS, 5);
  assert.deepEqual(visibleItems(items(4)), { shown: items(4), hidden: 0 });
  const wide = visibleItems(items(12));
  assert.equal(wide.shown.length, 5);
  assert.equal(wide.hidden, 7);
  assert.deepEqual(wide.shown.map(item => item.main.label), ['c0', 'c1', 'c2', 'c3', 'c4']);   // the panel's own order decides
  const stacked = visibleItems(items(12), { stacked: true });
  assert.equal(stacked.shown.length, 10);
  assert.equal(stacked.hidden, 2);
});

test('the command in use is swapped into the last place shown', () => {
  const fit = visibleItems(items(9), { keep: command => command.label === 'c7' });
  assert.deepEqual(fit.shown.map(item => item.main.label), ['c0', 'c1', 'c2', 'c3', 'c7']);
  assert.equal(fit.hidden, 4);
  const already = visibleItems(items(9), { keep: command => command.label === 'c1' });
  assert.deepEqual(already.shown.map(item => item.main.label), ['c0', 'c1', 'c2', 'c3', 'c4']);
});

test('no panel of the real ribbon is wider than the limit once cut', () => {
  for (const tab of COMMAND_TABS) for (const panel of tab.panels || []) {
    const { shown } = visibleItems(groupCommands(panel.commands || []), { stacked: panel.stacked });
    const columns = panel.stacked ? Math.ceil(shown.length / 2) : shown.length;
    assert.ok(columns <= RIBBON_COLUMNS, `${tab.id}/${panel.label}: ${columns}`);
  }
});

test('the Solid tab Create panel shows Sweep next to Loft in the front row (pass 8: it was in the drop-down)', () => {
  const panel = COMMAND_TABS.find(tab => tab.id === 'model').panels.find(row => row.label === 'Create');
  const { shown } = visibleItems(groupCommands(panel.commands), { columns: panel.columns });
  const names = shown.map(item => item.main.group || item.main.label);
  for (const wanted of ['Extrude', 'Cut', 'Revolve', 'Hole', 'Sweep', 'Loft']) assert.ok(names.includes(wanted), `${wanted} is on the front row: ${names}`);
});

test('a sweep dialog asks for the path (or a path solid) first: one of the two is needed although each is optional', async () => {
  const { missingRequired } = await import('./src/moduleCommands.js');
  const describe = { parameters: [{ name: 'profile', required: true, default: null }, { name: 'path', required: false, default: null }, { name: 'pathSolid', required: false, default: null }, { name: 'twist', required: false, default: '0 deg' }] };
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile' }), ['path']);
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile', path: 'b.path' }), []);
  assert.deepEqual(missingRequired(describe, { profile: 'a.profile', pathSolid: 'c.solid' }), []);
  assert.deepEqual(missingRequired({ parameters: [{ name: 'path', required: false, default: null }] }, {}), [], 'a class without the pair is untouched');
});
