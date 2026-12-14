import test from 'node:test';
import assert from 'node:assert/strict';
import { ribbonActions } from './src/commandMap.js';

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
