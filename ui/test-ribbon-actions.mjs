import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { ribbonActions } from './src/commandMap.js';
import { filterCommands } from './src/commandSearch.js';

// Pass 18: Drive joints and the other model actions of the ribbon were missing from the command palette.
test('the palette gets the model actions of the ribbon, each once', () => {
  const rows = ribbonActions(), actions = rows.map(row => row.action);
  assert.equal(new Set(actions).size, actions.length);
  for (const wanted of ['parameters:drive', 'parameters:drag', 'parameters:reach', 'inspect:interference', 'parameters:positions']) assert.ok(actions.includes(wanted), wanted);
  assert.ok(rows.every(row => row.label && row.tab && row.panel));
  // pass 23: the exports (DXF, bend table, nest ...) were not in Ctrl+K at all
  for (const wanted of ['export:dxf', 'export:bends', 'export:sheetcheck', 'export:nest', 'export:nestcsv']) assert.ok(actions.includes(wanted), wanted);
  assert.ok(!actions.includes('export:sketchdxf'), 'needs a picked sketch');
  assert.ok(!actions.some(action => /^(view|sketch):/.test(action)), 'view and sketch actions have their own entries');
});

// 2026-12-14: "Model sizes" and Enter closed a file named Sizes: the command was not in the list, "Close tab: Sizes" was its only row.
test('a search for a view command or for the open model never ends on closing it', () => {
  const rows = [{ id: 'tab-close', label: 'Close tab: Sizes', group: 'Tabs', keywords: 'close model tab x' }, { id: 'open:User Library/Try/Sizes.mt', label: 'Open Sizes', group: 'Try', keywords: 'model' },
    ...ribbonActions().map(row => ({ id: `ribbon:${row.action}`, label: row.label, group: `${row.tab} · ${row.panel}`, keywords: `ribbon command ${row.tip || ''}` }))];
  assert.equal(filterCommands(rows, 'Model sizes')[0].id, 'ribbon:dimensions');
  assert.equal(filterCommands(rows, 'sizes').at(-1).id, 'tab-close');
  assert.equal(filterCommands(rows, 'wireframe')[0].id, 'ribbon:style:wireframe');
  for (const asked of ['close', 'close tab', 'clo sizes']) assert.equal(filterCommands(rows, asked)[0].id, 'tab-close', asked);
});

test('the status bar shows no counts of a model that was closed', () => {
  assert.match(readFileSync(new URL('./src/StatusBar.jsx', import.meta.url), 'utf8'), /\{stats && name && !sketchStats && <>/);
});
