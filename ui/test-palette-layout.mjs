// 2026-12-11: one row of chips (All, Commands, Models, Help, Learn, More) and a search's hits as commands by name, then models, then the rest.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { chipRows, inScope, kindRows, scopeLabel } from './src/commandSearch.js';

const fillet = { id: 'insert:Geometry.Operations.FilletEdges', label: 'Insert FilletEdges', group: 'Insert · Operations' };
const weld = { id: 'insert:Geometry.Weldments.WeldAtContact', label: 'Insert WeldAtContact', group: 'Insert · Weld', keywords: 'fillet weld' };
const model = { id: 'open:Standard Library/Geometry/07Operations/FilletEdges.mt', label: 'Open FilletEdges', group: 'Standard Library / Geometry / 07Operations' };

test('the chip row is Commands, Models and the front families; the rest go under More', () => {
  assert.deepEqual(chipRows(['Navigate', 'File', 'Help', 'Model', 'Learn']), { front: ['@commands', '@models', 'Help', 'Learn'], more: ['Navigate', 'File', 'Model'] });
  assert.deepEqual(chipRows(['File']), { front: ['@commands', '@models'], more: ['File'] });
  assert.equal(scopeLabel('@models'), 'Models');
});

test('Commands, Models and a family each narrow the list', () => {
  assert.ok(inScope(fillet, '@commands') && !inScope(model, '@commands'));
  assert.ok(inScope(model, '@models') && !inScope(fillet, '@models'));
  assert.ok(inScope(fillet, 'Insert') && !inScope(fillet, 'Help') && inScope(fillet, ''));
});

test('a search lists commands named by it, then models, then commands found only by keywords', () => {
  const { rows, order } = kindRows([model, weld, fillet], 'fillet');
  assert.deepEqual(rows.map(row => row.head || row.command.label), ['Commands', 'Insert FilletEdges', 'Models', 'Open FilletEdges', 'Other commands', 'Insert WeldAtContact']);
  assert.deepEqual(order, [fillet, model, weld]);
});

test('one kind alone gets no heading', () => {
  assert.deepEqual(kindRows([fillet, weld], 'insert').rows, [{ command: fillet }, { command: weld }]);
});

test('the top bar has a search box, wide in the middle of the Start screen, and About first on the right', () => {
  const app = fs.readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /const searchBox = <button[^\n]*search-box[^\n]*<span>\{t\('Search commands and models'\)\}<\/span><kbd>Ctrl K<\/kbd>/);
  assert.match(app, /\{startOpen \? <div className="topbar-views topbar-search-slot">\{searchBox\}<\/div>/);
  const actions = app.slice(app.indexOf('<div className="topbar-actions">'));
  assert.ok(actions.indexOf('about-toggle') < actions.indexOf('zen-exit') && actions.indexOf('about-toggle') < actions.indexOf('{!startOpen && searchBox}'), 'About is first on the row');
});
