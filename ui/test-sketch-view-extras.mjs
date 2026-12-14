// Design tools audit 2026-12-08: the sketch grid (SK-086), the Sketch tab kept in front (SK-087) and the helper out of the way (SK-089).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { gridStep } from './src/sketch/sketchGrid.js';
import { TUCK_SELECTOR, helperTucked, launcherStyle } from './src/help/helperTuck.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('SK-086: the grid is off at first, has a spacing option and contrast tokens', () => {
  assert.equal(gridStep(2000), 0.01, 'adaptive: 10 mm at 2 px per mm');
  assert.equal(gridStep(2000, 0.005), 0.005, 'a set 5 mm spacing is kept');
  assert.equal(gridStep(200, 0.005), 0.05, 'zoomed far out: every tenth line');
  assert.equal(gridStep(2000, 0), gridStep(2000));
  const editor = read('./src/sketch/SketchEditor.jsx');
  assert.match(editor, /points: true, grid: false, autoFinish: false/);
  assert.match(editor, /gridStep\(v\.scale, \(Number\(getValues\(\)\['sketch\.gridSpacing'\]\) \|\| 0\) \/ 1000\)/);
  assert.match(read('./src/settings.js'), /define\('sketch\.gridSpacing', 'Sketch editing', 'Grid spacing in mm \(0: follows the zoom\)', 'number', 0/);
  assert.match(read('./src/sketch/sketch.css'), /\.sk-grid \{ stroke: var\(--sk-grid\);/);
  assert.equal(read('./src/styles.css').split('--sk-grid-major:').length - 1, 3, 'light, dark, dark media');
});

test('SK-087: a tab gained while a sketch is open does not take the Sketch tab\'s place', () => {
  assert.match(read('./src/Ribbon.jsx'), /if \(fresh && !home && !featureCommandRecent\(\) && !wasSketching\.current && allTabs\.some/);
});

test('SK-089: the helper steps out while a sketch or a feature panel is open', () => {
  const page = found => ({ querySelector: selector => (selector === TUCK_SELECTOR && found ? {} : null) });
  assert.equal(helperTucked(page(true)), true);
  assert.equal(helperTucked(page(false)), false);
  assert.deepEqual(launcherStyle({ tucked: true }), { visibility: 'hidden', pointerEvents: 'none' });
  assert.equal(launcherStyle({ tucked: true, open: true }), null, 'his open window stays');
  assert.deepEqual(launcherStyle({ inert: true }), { pointerEvents: 'none', opacity: 0.4 });
  assert.match(TUCK_SELECTOR, /\.sketch-editor/);
  assert.match(TUCK_SELECTOR, /\.feature-slot > \*/);
  assert.match(read('./src/help/HelpBot.jsx'), /\.\.\.launcherStyle\(\{ tucked, inert, open \}\)/);
});

test('SK-088: the Relations list and Inspect dock in the right-hand column with Properties', () => {
  const editor = read('./src/sketch/SketchEditor.jsx'), panels = read('./src/sketch/SketchPanels.jsx');
  assert.match(editor, /const dockSide = element => slot \? createPortal\(element, slot\) : element;/);
  assert.match(editor, /panel === 'constrainer' && dockSide\(<ConstrainerPanel docked=\{Boolean\(slot\)\}/);
  assert.match(editor, /panel === 'inspect' && dockSide\(<InspectPanel docked=\{Boolean\(slot\)\}/);
  assert.equal(panels.split("className={`sk-side-panel${docked ? ' docked' : ''}`}").length - 1, 2);
  assert.match(read('./src/sketch/sketch.css'), /\.sk-side-panel\.docked \{ position: static;/);
});
