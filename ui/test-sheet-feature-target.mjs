import test from 'node:test';
import assert from 'node:assert/strict';
import { prefillBindings } from './src/commandMap.js';

// Pass 24: a Slot guessed the flat pattern (blank.solid) because it was the newest solid; a sheet-metal feature belongs in the folded part.
const rows = [{ text: 'base.solid', type: 'Solid', from: 'Geometry.SheetMetal.BaseFlange' }, { text: 'walls.solid', type: 'Solid', from: 'Geometry.SheetMetal.EdgeFlange' },
  { text: 'flat.solid', type: 'Solid', from: 'Geometry.SheetMetal.FlatPattern' }];
const slot = { class: 'Geometry.SheetMetal.Slot', inputs: [{ name: 'sheet', type: 'Solid', required: true }] };

test('a slot goes into the folded part, not the flat pattern', () => {
  assert.equal(prefillBindings(slot, rows).sheet, 'walls.solid');
});
test('a refold still takes the unfolded sheet', () => {
  const refold = { class: 'Geometry.SheetMetal.Refold', inputs: [{ name: 'sheet', type: 'Solid', required: true }] };
  assert.equal(prefillBindings(refold, [...rows, { text: 'open.solid', type: 'Solid', from: 'Geometry.SheetMetal.Unfold' }]).sheet, 'open.solid');
});
test('with only a flat pattern about it is still the one offered', () => {
  assert.equal(prefillBindings(slot, [rows[2]]).sheet, 'flat.solid');
});

import { suggestionsFor } from './src/moduleCommands.js';
test('a solid moved aside from the flat pattern is still a flat solid', () => {
  const catalog = [{ class: 'Geometry.SheetMetal.EdgeFlange', outputs: [{ name: 'solid', type: 'Solid' }] }, { class: 'Geometry.SheetMetal.FlatPattern', outputs: [{ name: 'solid', type: 'Solid' }] },
    { class: 'Geometry.Operations.TranslateSolid', outputs: [{ name: 'solid', type: 'Solid' }] }];
  const modules = [{ name: 'walls', class: 'Geometry.SheetMetal.EdgeFlange', bindings: {} }, { name: 'flat', class: 'Geometry.SheetMetal.FlatPattern', bindings: { sheet: 'walls.solid' } },
    { name: 'blank', class: 'Geometry.Operations.TranslateSolid', bindings: { solid: 'flat.solid' } }];
  assert.equal(prefillBindings(slot, suggestionsFor(modules, catalog)).sheet, 'walls.solid');
});
