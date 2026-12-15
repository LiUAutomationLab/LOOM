// Hide the ribbon (2026-12-09): a setting hides the whole ribbon; a thin bar, Ctrl+F1 and the palette bring it back
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { BY_ID } from './src/settings.js';
const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
test('the ribbon can be hidden entirely and brought back', () => {
  assert.equal(BY_ID.get('layout.ribbonHidden')?.default, false);
  const ribbon = read('Ribbon.jsx'), app = read('App.jsx');
  assert.match(ribbon, /ribbon-hidden-bar[\s\S]*updateSetting\('layout\.ribbonHidden', false\)/, 'the thin bar shows it again');
  assert.match(ribbon, /updateSetting\('layout\.ribbonHidden', true\)[\s\S]*Hide the ribbon/, 'the tabs menu hides it');
  assert.match(ribbon, /hidden=\{hiddenRibbon\}/, 'hidden by style, so dialogs it opened (portals) stay');
  assert.match(app, /event\.key === 'F1' && \(event\.ctrlKey/, 'Ctrl+F1 toggles it');
  assert.match(app, /id: 'ribbon-hide'/, 'the command palette has it');
});
test('a workspace with a ribbon keeps its ribbon row when the side panel is hidden', () => {
  assert.ok(readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8').includes('.library-view.dock-hidden .workspace:has(> .ribbon) { grid-template-rows: auto minmax(0, 1fr) !important; }'), 'beats the !important dock-hidden rule');
});
test('a ribbon folded to its tabs is a compact strip with a clear button', () => {
  const ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8'), css = readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');
  assert.match(ribbon, /ribbon\$\{collapsed \? ' ribbon-collapsed' : ''\}/);
  assert.ok(ribbon.includes("Show the ribbon's buttons"));
  assert.ok(css.includes('.ribbon.ribbon-collapsed .ribbon-space-button small { display: none; }'));
});
