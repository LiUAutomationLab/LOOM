// Production audit 2026-12-18: the shop and batch sent with each output, the toolpath read from G-code, CSV shown as a table, and the dialogs compile.
import assert from 'node:assert/strict';
import test from 'node:test';
import { build } from 'esbuild';
import { CAM_DEFAULTS, filamentText, gcodePaths, parseCsv, productionQuery, readProduction, saveProduction } from './src/p6/productionPrefs.js';

const memory = () => { const kept = {}; return { getItem: key => kept[key] ?? null, setItem: (key, value) => { kept[key] = value; } }; };

test('the shop and the batch go with the outputs that use them, and only when they differ from the default', () => {
  const store = memory();
  assert.deepEqual(productionQuery('cost', readProduction(store)), {});
  const kept = saveProduction({ shop: 'Our shop', quantity: '20.4', cam: { tool: 3, post: 'grbl' } }, store);
  assert.equal(kept.quantity, 20);
  assert.deepEqual(productionQuery('cost', readProduction(store)), { shop: 'Our shop', quantity: '20' });
  assert.deepEqual(productionQuery('kerfdxf', readProduction(store)), { shop: 'Our shop' });       // a kerf DXF is one product's parts
  assert.deepEqual(productionQuery('step', readProduction(store)), {});
  assert.deepEqual(productionQuery('camgcode', readProduction(store)), { shop: 'Our shop', post: 'grbl', tool: '3' });
  assert.equal(saveProduction({ quantity: 0 }, store).quantity, 1);
  assert.equal(readProduction(store).cam.tabs, CAM_DEFAULTS.tabs);
});

test('G-code becomes cutting lines and rapid moves, with arcs as steps', () => {
  const { cuts, rapids } = gcodePaths('G0 X0 Y0\nG0 Z1\nG1 Z-1 F200\nG1 X10 Y0\nG3 X10 Y10 I0 J5\nG0 Z5\nG0 X20 Y0\n');
  assert.equal(cuts.length, 1);
  assert.equal(rapids.length, 1);
  const last = cuts[0].at(-1);
  assert.ok(Math.abs(last[0] - 10) < 1e-9 && Math.abs(last[1] - 10) < 1e-9);
  assert.ok(cuts[0].some(([x]) => x > 14.9));      // the arc bulges out to x = 15
});

test('a CSV with quotes and notes reads as a table', () => {
  const { header, rows, notes } = parseCsv('part,detail,status\ntray,"walls, 2 mm",ok\n"# a note"\n');
  assert.deepEqual(header, ['part', 'detail', 'status']);
  assert.deepEqual(rows, [['tray', 'walls, 2 mm', 'ok']]);
  assert.deepEqual(notes, ['a note']);
});

test('the Production dialogs compile', async () => {
  const result = await build({ entryPoints: ['src/p6/P6Dialogs.jsx'], bundle: true, write: false, logLevel: 'silent', format: 'esm', jsx: 'automatic', loader: { '.js': 'jsx', '.css': 'empty' }, external: ['react', 'react-dom', 'lucide-react', 'three', '@xyflow/react', 'react/jsx-runtime'] });
  assert.equal(result.errors.length, 0);
});

test('filament with no density in the slicer is weighed with the part material', () => {
  assert.equal(filamentText({ filament_g: 3.71 }, null), '3.7 g');
  assert.equal(filamentText({ filament_g: null, filament_cm3: 8.39 }, { total_mass_kg: 0.00104, total_volume_m3: 1e-6 }), "8.7 g (8.4 cm3 at the part's 1.04 g/cm3)");
  assert.equal(filamentText({ filament_g: null, filament_cm3: 8.39 }, null), '8.4 cm3');
});

test('a ribbon button that names a target (a Preview output, a container focus) sends it with its action', async () => {
  const { COMMAND_TABS } = await import('./src/commandMap.js');
  const targeted = COMMAND_TABS.flatMap(tab => (tab.panels || []).flatMap(panel => panel.commands || [])).filter(command => command.target);
  assert.ok(targeted.some(command => command.target.format === 'moldcheck'));
  const ribbon = await import('node:fs').then(fs => fs.readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8'));
  assert.match(ribbon, /runAction\(command\.action, command\.target\)/);   // the click passes it on
  const seen = [], target = new EventTarget();
  globalThis.window = Object.assign(target, { localStorage: memory(), setTimeout, addEventListener: target.addEventListener.bind(target), dispatchEvent: target.dispatchEvent.bind(target) });
  window.addEventListener('mt-action', event => seen.push(event.detail));
  const { runAction } = await import('./src/actions.js');
  for (const command of targeted) runAction(command.action, command.target);
  assert.deepEqual(seen.map(detail => detail.target), targeted.map(command => command.target));   // none dropped on the way to the dialog
});

test('the Fabrication sheet button makes a drawing document that Documents opens (PRD-042)', async () => {
  const fs = await import('node:fs');
  const read = name => fs.readFileSync(new URL(name, import.meta.url), 'utf8');
  const { COMMAND_TABS } = await import('./src/commandMap.js');
  const buttons = COMMAND_TABS.flatMap(tab => (tab.panels || []).flatMap(panel => panel.commands || [])).filter(command => /^Fabrication (sheet|drawing)$/.test(command.label));
  assert.ok(buttons.length >= 2);
  for (const command of buttons) assert.equal(command.action, 'make:fabdrawing');
  assert.match(read('./src/p6/P6Dialogs.jsx'), /action === 'make:fabdrawing'\) \{ if \(sourcePath\) drawFabrication\(sourcePath\)/);
  assert.match(read('./src/drawingStage.js'), /kind: 'fabrication'/);
});
