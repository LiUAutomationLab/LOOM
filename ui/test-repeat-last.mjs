// Audit PF-004 (2026-12-09): Repeat last feature after a Cut opens Extrude with operation cut again, not a plain Extrude.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { buildRibbon } from './src/commandMap.js';
import { buttonBindings, rememberInsert, repeatOf } from './src/repeatLast.js';

const EXTRUDE = 'Geometry.Solids.Extrude';
const tabs = buildRibbon([{ class: EXTRUDE, inputs: [], outputs: [] }]);

test('a Cut repeats as a Cut, an Extrude as an Extrude', () => {
  const row = { class: EXTRUDE };
  assert.deepEqual(repeatOf(rememberInsert(row, 'Cut'), tabs), { row, group: 'Cut', bindings: { operation: '"cut"' } });
  assert.deepEqual(repeatOf(rememberInsert(row, 'Extrude'), tabs).bindings, {});
  assert.deepEqual(repeatOf(rememberInsert(row, null), tabs).bindings, {});     // opened from the palette or a menu: nothing filled in
  assert.equal(repeatOf(null, tabs), null);
  assert.deepEqual(buttonBindings(tabs, EXTRUDE, 'Nope'), {});
});

test('the ribbon remembers the button group and repeats through it', () => {
  const source = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  assert.match(source, /lastInserted\.current = rememberInsert\(inserting, runGroup\.current\)/);
  assert.match(source, /repeatOf\(lastInserted\.current, allTabs\)/);
  assert.match(source, /runGroup\.current = again\.group; openInsert\(again\.row, again\.bindings\)/);
});
