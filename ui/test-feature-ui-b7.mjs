// Batch 7 of the design-tools audit (2026-12-08): feature panel, handles, Browser, reference geometry, view, measure, units and keys.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

const source = path => readFileSync(new URL(path, import.meta.url), 'utf8');

// Audit PF-058 (2026-12-08): the Fit button's tooltip names its real key, F6 (F is Fillet in the 3D view).
test('the Fit tooltips say F6, not F', () => {
  assert.match(source('./src/ThreeWireframe.jsx'), /title="Fit view \(F6\)"/);
  assert.ok(!/title="Fit view \(F\)"/.test(source('./src/ThreeWireframe.jsx')));
  assert.match(source('./src/commandMap.js'), /fills the view \(F6\)/);
});

// Audit PF-057 (2026-12-08): Ctrl+Q and Ctrl+B rebuild every feature, as SolidWorks' forced rebuild and rebuild.
test('Ctrl+Q and Ctrl+B run Compute all (file:reload)', async () => {
  const { allCommands } = await import('./src/commandRegistry.js');
  const { buildKeymap } = await import('./src/keybindings.js');
  const keymap = buildKeymap(allCommands([]), {});
  assert.equal(keymap.get('Ctrl+Q'), 'file:reload');
  assert.equal(keymap.get('Ctrl+B'), 'file:reload');
});

// Audit SK-030 (2026-12-08): the sketch keys are part of the one key map, in their own scope; Coincident, Construction and Offset have keys.
test('sketch keys: defaults, own scope, Shift+letter falls back to the letter, and new keys for Coincident, Construction and Offset', async () => {
  const { SKETCH_KEY_COMMANDS, sketchKeymap, sketchKeyCommand } = await import('./src/sketch/sketchKeys.js');
  const map = sketchKeymap({});
  const press = (key, extra = {}) => sketchKeyCommand({ key, shiftKey: false, ctrlKey: false, altKey: false, metaKey: false, ...extra }, map);
  assert.equal(press('l'), 'line'); assert.equal(press('d'), 'dimension'); assert.equal(press('t'), 'perpendicular'); assert.equal(press('g'), 'tangent');
  assert.equal(press('C', { shiftKey: true }), 'coincident'); assert.equal(press('X', { shiftKey: true }), 'construction-toggle'); assert.equal(press('O', { shiftKey: true }), 'offset');
  assert.equal(press('G', { shiftKey: true }), 'loupe'); assert.equal(press('T', { shiftKey: true }), 'over-geometry');
  assert.equal(press('L', { shiftKey: true }), 'line', 'Shift with an unbound letter still draws');
  assert.equal(press('l', { ctrlKey: true }), null);
  assert.ok(SKETCH_KEY_COMMANDS.every(row => row.scope === 'sketch' && row.id.startsWith('sketch:')));
  // a key the person gives a sketch command is honoured, also for a ribbon-only sketch command
  const mine = sketchKeymap({ 'sketch:line': ['Y'], 'sketch:rect:centre': ['Shift+R'] });
  assert.equal(sketchKeyCommand({ key: 'y' }, mine), 'line');
  assert.equal(sketchKeyCommand({ key: 'R', shiftKey: true }, mine), 'rect:centre');
  assert.equal(sketchKeyCommand({ key: 'l' }, mine), null);
});

test('a sketch key never clashes with a 3D key: conflicts and bind stay in their scope', async () => {
  const { allCommands } = await import('./src/commandRegistry.js');
  const { bind, buildKeymap, conflicts, effectiveKeys } = await import('./src/keybindings.js');
  const commands = allCommands([]);
  const line = commands.find(row => row.id === 'sketch:line');
  assert.equal(line.scope, 'sketch'); assert.deepEqual(line.defaults, ['L']); assert.equal(line.group, 'Sketch');
  assert.equal(commands.filter(row => row.id === 'sketch:line').length, 1, 'listed once');
  assert.ok(!buildKeymap(commands, {}).has('Shift+C') || buildKeymap(commands, {}).get('Shift+C') !== 'sketch:coincident', 'the 3D map has no sketch command');
  assert.equal(conflicts(commands, {}, 'V', 'sketch:line').map(row => row.id).join(), 'sketch:vertical');
  const next = bind(commands, {}, 'sketch:line', 'V');
  assert.deepEqual(effectiveKeys(commands.find(row => row.id === 'visibility:toggle'), next), ['V'], 'the 3D V is untouched');
  assert.deepEqual(effectiveKeys(commands.find(row => row.id === 'sketch:vertical'), next), []);
});

test('the sketch editor reads its keys from the key map (no fixed letter table, no fixed Shift+G / Shift+T)', () => {
  const editor = source('./src/sketch/SketchEditor.jsx'), keys = source('./src/sketch/sketchKeyHandler.js');      // the key handler moved out (audit SK-046)
  assert.match(keys, /sketchKeyCommand\(event, sketchKeymap\(getValues\(\)\['shortcuts\.bindings'\]\)\)/);
  assert.ok(!/const KEYS = \{ l: 'line'/.test(editor) && !/const KEYS = \{ l: 'line'/.test(keys));
  assert.ok(!/lower === 'g'\) setLoupe/.test(editor) && !/lower === 'g'\) setLoupe/.test(keys));
  assert.match(editor, /name === 'loupe'\) setLoupe/);
});

// Audit PF-040, SK-083 (2026-12-08): the SolidWorks keys profile: views on Ctrl+1..8, F fits, S opens the S bar, T and G in a sketch.
test('SolidWorks keys: views, Fit, S bar, and the sketch T and G', async () => {
  const { allCommands } = await import('./src/commandRegistry.js');
  const { PRESETS, presetValues } = await import('./src/profilePresets.js');
  const { buildKeymap } = await import('./src/keybindings.js');
  const { sketchKeymap, sketchKeyCommand } = await import('./src/sketch/sketchKeys.js');
  const commands = allCommands([]);
  const overrides = presetValues(PRESETS.find(p => p.name === 'SolidWorks keys'), { commands })['shortcuts.bindings'];
  const map = buildKeymap(commands, overrides);
  for (const [chord, id] of [['Ctrl+1', 'view:front'], ['Ctrl+2', 'view:back'], ['Ctrl+3', 'view:left'], ['Ctrl+4', 'view:right'], ['Ctrl+5', 'view:top'], ['Ctrl+6', 'view:bottom'],
    ['Ctrl+7', 'view:iso'], ['Ctrl+8', 'view:normal-to'], ['F', 'fit'], ['F6', 'fit'], ['1', 'view:front'], ['S', 'shortcut-bar'], ['X', 'pickmode:face'], ['Ctrl+Q', 'file:reload']]) assert.equal(map.get(chord), id, chord);
  const sketch = sketchKeymap(overrides);
  assert.equal(sketchKeyCommand({ key: 't' }, sketch), 'over-geometry');
  assert.equal(sketchKeyCommand({ key: 'g' }, sketch), 'loupe');
  assert.equal(sketchKeyCommand({ key: 's' }, sketch), 'shortcut-bar');
  assert.equal(sketchKeyCommand({ key: 'l' }, sketch), 'line', 'the other sketch letters stay');
});

// Audit X-007, PF-039 (2026-12-08): one ring serves the S bar (a key) and the mouse gestures (a right-drag).
test('S bar ring: default commands per mode, customisable, geometry of the slices, gestures only where the right button is free', async () => {
  const { allCommands } = await import('./src/commandRegistry.js');
  const { barItems, barIds, toggleInBar, sliceAt, slicePosition, gesturesOn, DEFAULT_BAR } = await import('./src/shortcutBar.js');
  const commands = allCommands([]);
  const sketch = barItems('sketch', {}, commands);
  assert.deepEqual(sketch.map(row => row.id), DEFAULT_BAR.sketch);
  assert.equal(sketch[0].label, 'Line'); assert.equal(sketch[0].icon, 'Slash');
  assert.ok(barItems('part', {}, commands).every(row => !row.id.startsWith('sketch:') || row.id === 'sketch:new'));
  assert.ok(barItems('part', { part: ['sketch:line', 'fit'] }, commands).every(row => row.id === 'fit'), 'a sketch command is not offered in the part ring');
  const mine = toggleInBar({}, 'sketch', 'sketch:offset');
  assert.deepEqual(barIds('sketch', mine), [...DEFAULT_BAR.sketch, 'sketch:offset']);
  assert.deepEqual(barIds('part', mine), DEFAULT_BAR.part, 'the other ring is kept');
  assert.deepEqual(barIds('sketch', toggleInBar(mine, 'sketch', 'sketch:line')), [...DEFAULT_BAR.sketch.slice(1), 'sketch:offset']);
  assert.equal(sliceAt(0, -60, 8), 0); assert.equal(sliceAt(60, 0, 8), 2); assert.equal(sliceAt(0, 60, 8), 4); assert.equal(sliceAt(-60, 0, 8), 6); assert.equal(sliceAt(3, 4, 8), -1);
  const right = slicePosition(2, 8, 100); assert.ok(Math.abs(right.x - 100) < 1e-9 && Math.abs(right.y) < 1e-9);
  assert.equal(gesturesOn({ 'nav.mapping': 'default' }), false, 'right pans in MT Studio\'s own mapping');
  assert.equal(gesturesOn({ 'nav.mapping': 'solidworks' }), true);
  assert.equal(gesturesOn({ 'nav.mapping': 'solidworks', 'nav.gestureMenu': false }), false);
});

test('the S bar is mounted once, opened by its key and by the sketch, and runs commands as their keys do', () => {
  assert.match(source('./src/App.jsx'), /<ShortcutBar commands=\{commands\} \/>/);
  assert.match(source('./src/actions.js'), /action === 'shortcut-bar'\) \{ fire\('mt-shortcut-bar'/);
  assert.match(source('./src/sketch/SketchEditor.jsx'), /name === 'shortcut-bar'\) window\.dispatchEvent\(new CustomEvent\('mt-shortcut-bar'/);
  const bar = source('./src/ShortcutBar.jsx');
  assert.match(bar, /addEventListener\('contextmenu', context, true\)/);
  assert.match(source('./src/ShortcutsEditor.jsx'), /toggleInBar\(bar, modeOf\(command\), command\.id\)/);
});

// Audit PF-059 (2026-12-08): the orientation gizmo offers the 12 edge and 8 corner views too (26 with the six axis ends).
test('view cube: 12 edges and 8 corners, each a camera pose; the 3D view draws and clicks them', async () => {
  const { GIZMO_DIAGONALS, GIZMO_ENDS, gizmoEnds } = await import('./src/viewGizmo.js');
  const { presetPose } = await import('./src/namedViews.js');
  assert.equal(GIZMO_DIAGONALS.filter(dot => dot.kind === 'edge').length, 12);
  assert.equal(GIZMO_DIAGONALS.filter(dot => dot.kind === 'corner').length, 8);
  assert.equal(GIZMO_DIAGONALS.length + GIZMO_ENDS.length, 26);
  const corner = GIZMO_DIAGONALS.find(dot => dot.id === 'dir:1,-1,1');
  assert.equal(corner.label, 'top front right');
  const pose = presetPose('dir:1,-1,1', [0, 0, 0], Math.sqrt(3));
  pose.position.forEach((value, index) => assert.ok(Math.abs(value - [1, 1, 1][index]) < 1e-9, `${pose.position}`));   // model (1,-1,1) is scene (1,1,1)
  assert.equal(presetPose('dir:nonsense', [0, 0, 0], 1), null);
  assert.equal(gizmoEnds([0, 0, 0, 1], 10, GIZMO_DIAGONALS).length, 20);
  const view = source('./src/ThreeWireframe.jsx');
  assert.match(view, /GIZMO_DIAGONALS\.map\(dot => <g key=\{dot\.id\} data-end=\{dot\.id\}/);
  assert.match(view, /gizmoEnds\(\[q\.x, q\.y, q\.z, q\.w\], GIZMO_RADIUS \* 0\.78, GIZMO_DIAGONALS\)/);
});

// Audit PF-055 (2026-12-08): the selection filter has planes, axes, sketches and points too.
test('reference selection filters: kinds of construction picks, settings, ribbon buttons, and the 3D view honours them', async () => {
  const { constructionKind, pickAllowed, REFERENCE_FILTERS } = await import('./src/selectFilters.js');
  const { BY_ID } = await import('./src/settings.js');
  const items = [{ module: 'sk1', kind: 'sketches' }, { module: 'ax', kind: 'lines' }];
  assert.equal(constructionKind('construction:sk1:0', items), 'sketches');
  assert.equal(constructionKind('construction:ax:0', items), 'lines');
  assert.equal(constructionKind('construction:pl:plane0', items), 'planes');
  assert.equal(constructionKind('construction:p:point2', items), 'points');
  assert.equal(constructionKind('body-1', items), null);
  assert.equal(pickAllowed('construction:sk1:0', items, { 'select.sketches': false }), false);
  assert.equal(pickAllowed('construction:ax:0', items, { 'select.sketches': false }), true);
  assert.equal(pickAllowed('body-1', items, { 'select.sketches': false, 'select.planes': false }), true);
  for (const [setting] of REFERENCE_FILTERS) { assert.equal(BY_ID.get(setting)?.default, true, setting); assert.match(source('./src/commandMap.js'), new RegExp(`action: 'setting:${setting.replace('.', '\.')}'`)); }
  const view = source('./src/ThreeWireframe.jsx');
  assert.match(view, /!pickAllowed\(hit, construction, getValues\(\)\)\) hit = null/);
  assert.match(view, /getValues\(\)\['select\.planes'\] === false \? null : planeAt\(event\)/);
});

// Audit PF-034 (2026-12-08): the 3D handle's value pill takes equations; the text goes to the field as typed.
test('handle pill: plain numbers stay with the pill, equations are worked out or passed on as typed', async () => {
  const { handleExpression } = await import('./src/handleExpression.js');
  assert.equal(handleExpression('40', undefined, 'mm'), null);
  assert.equal(handleExpression('40 mm', undefined, 'mm'), null);
  assert.deepEqual(handleExpression('40/2', undefined, 'mm'), { text: '40/2', value: 0.02 });
  assert.ok(Math.abs(handleExpression('2*12.5 mm', undefined, 'mm').value - 0.025) < 1e-12);
  assert.deepEqual(handleExpression('inputs.width/2', undefined, 'mm'), { text: 'inputs.width/2', value: null });
  assert.ok(Math.abs(handleExpression('inputs.width/2', undefined, 'mm', [{ name: 'width', default: '40 mm' }]).value - 0.02) < 1e-12);
  assert.equal(handleExpression('90/2', 'deg').value, 45);
  assert.equal(handleExpression('2*3', 'count').value, 6);
  assert.ok(handleExpression('5 +', undefined, 'mm').error);
  const view = source('./src/ThreeWireframe.jsx'), form = source('./src/ModuleForm.jsx');
  assert.match(view, /handleExpression\(text, handle\.unit, displayUnit\.current\)/);
  assert.match(form, /event\.detail\.text \?\? lengthText\(metres/);
  assert.match(form, /event\.detail\.text !== undefined \? event\.detail\.text :/);
});

// Audit PF-033 (2026-12-08): a click on the growth arrow (no drag) reverses the feature.
test('a click on the growth arrow sends mt-direction-flip and the panel turns Reverse (or the sign) over', () => {
  const view = source('./src/ThreeWireframe.jsx'), form = source('./src/ModuleForm.jsx');
  assert.match(view, /if \(!handleDrag\.moved && !handleDrag\.second && handle\?\.kind === 'axis'\) window\.dispatchEvent\(new CustomEvent\('mt-direction-flip'\)\)/);
  assert.match(view, /Math\.hypot\(event\.clientX - handleDrag\.startX, event\.clientY - handleDrag\.startY\) < 4/);
  assert.match(form, /addEventListener\('mt-direction-flip', onFlip\)/);
  assert.match(form, /\[hint\.reverse\]: reverseValue\(previous\[hint\.reverse\]\)/);
});

// Audit PF-032 (2026-12-08): a second arrow for Direction 2 and a mid plane; angle handles for Revolve and draft.
test('second arrow: shown for Direction 2 and a mid plane, dragging it sets distance2 (or the whole mid-plane thickness)', async () => {
  const { secondArrow, secondArrowDrag, arrowLengths } = await import('./src/directionArrows.js');
  const { directionHintFor } = await import('./src/moduleCommands.js');
  const hint = directionHintFor('Geometry.Solids.Extrude');
  const params = [{ name: 'end', default: 'blind' }, { name: 'end2', default: 'none' }, { name: 'distance2', default: '10 mm' }];
  assert.equal(secondArrow(hint, {}, params), null, 'one direction: one arrow');
  assert.deepEqual(secondArrow(hint, { end2: 'blind', distance2: '5 mm' }, params), { second: '5 mm' });
  assert.deepEqual(secondArrow(hint, { end: 'mid plane' }, params), { mid: true });
  assert.equal(secondArrow(directionHintFor('Geometry.Solids.Rib'), {}, []), null);
  assert.deepEqual(secondArrowDrag(hint, { end2: 'blind' }, { length: 0.004, second: true }, { units: 'mm', decimals: 1 }), { distance2: '4 mm' });
  assert.equal(secondArrowDrag(hint, { end2: 'blind' }, { length: 0.004 }, { units: 'mm' }), null, 'the first arrow is the first arrow');
  assert.deepEqual(secondArrowDrag(hint, { end: 'mid plane' }, { length: 0.004 }, { units: 'mm', decimals: 0 }), { distance: '8 mm' });
  assert.deepEqual(arrowLengths({ mid: true }, 0.02, null), { length: 0.01, length2: 0.01 });
  assert.deepEqual(arrowLengths({}, -0.02, 0.005), { length: 0.02, length2: 0.005 });
  const view = source('./src/ThreeWireframe.jsx');
  assert.match(view, /class="vh-second"/);
  assert.match(view, /detail: \{ length: Math\.max\(0, distance \* handle\.sign2\), second: true \}/);
  assert.match(source('./src/LibraryWorkspace.jsx'), /arrowLengths\(detail, typed,/);
});

test('angle handles: Revolve (both directions) and Draft faces always; Extrude\'s draft only while its box is edited', async () => {
  const { valueHandleFor } = await import('./src/moduleCommands.js');
  assert.equal(valueHandleFor('Geometry.Solids.RevolveProfile').field, 'angle');
  assert.equal(valueHandleFor('Geometry.Solids.RevolveProfile', 'angle2').field, 'angle2');
  assert.equal(valueHandleFor('Geometry.Surfaces.RevolveSurface').unit, 'deg');
  assert.equal(valueHandleFor('Geometry.Operations.DraftFaces').anchor, 'pick');
  assert.equal(valueHandleFor('Geometry.Solids.Extrude'), null, 'the growth arrow stays');
  assert.equal(valueHandleFor('Geometry.Solids.Extrude', 'draft').field, 'draft');
  assert.equal(valueHandleFor('Geometry.Solids.Extrude', 'draft2').min, -89);
  assert.equal(valueHandleFor('Geometry.Operations.FilletEdges').field, 'radius', 'others unchanged');
});

// Audit PF-035 (2026-12-08): Suppress offers "Suppress with dependents" beside "Suppress anyway" (server: module.suppress cascade, tests/test_studio_commands.py).
test('Suppress of a used feature offers Suppress with dependents (cascade)', () => {
  const tree = source('./src/BrowserTree.jsx'), ask = source('./src/AskDialog.jsx');
  assert.match(tree, /alternative: \{ label: 'Suppress with dependents', onSubmit: \(\) => \{ setAsk\(null\); run\('module\.suppress', \{ name: module\.name, cascade: true \}\); \} \}/);
  assert.match(ask, /\{alternative && <button type="button" className="button" onClick=\{alternative\.onSubmit\}>\{alternative\.label\}<\/button>\}/);
});

// Audit PF-053 (2026-12-08): the edit panel has a pushpin: OK applies and the panel stays open.
test('edit panel pushpin keeps the panel open after OK', () => {
  const form = source('./src/ModuleForm.jsx'), tree = source('./src/BrowserTree.jsx');
  assert.match(form, /\{!inserting && <button type="button" className=\{`icon-button module-pin/);
  assert.match(form, /const keep = !inserting && pinned;/);
  assert.match(form, /again \|\| keep\);/);
  assert.match(tree, /onSubmit=\{async \(bindings, name, options, preview, keep\) => \{/);
  assert.match(tree, /preview\); if \(!keep\) setEditing\(null\); \}\} \/>/);
});

// Audit PF-056 (2026-12-08): two selected bodies: the kernel's exact distance replaces the bounding-box gap.
test('selection bar: exact distance of two bodies in place of the box gap', async () => {
  const { describeSelection, withExactGap } = await import('./src/selectionMeasure.js');
  const two = describeSelection([{ label: 'a', bounds: { min: [0, 0, 0], max: [0.01, 0.01, 0.01] } }, { label: 'b', bounds: { min: [0.03, 0, 0], max: [0.04, 0.01, 0.01] } }]);
  assert.match(two.text, /^box gap 20 mm · /);
  assert.match(withExactGap(two, { distance: 0.0215 }).text, /^distance 21\.5 mm · centres/);
  assert.match(withExactGap(two, { distance: 0 }).text, /^touching · /);
  assert.equal(withExactGap(two, null), two);
  const view = source('./src/ThreeWireframe.jsx'), hook = source('./src/useExactGap.js');
  assert.match(view, /summary=\{withExactGap\(selectionSummary, exactGap\)\}/);
  assert.match(hook, /kind: 'measure', options/);
});

// Audit PF-061 (2026-12-08): Measure takes up to 16 picks, a distance mode and a projection (kernel: tests/test_p5_analysis.py).
test('measure panel: distance mode and projection choices', () => {
  const panel = source('./src/AnalysisPanel.jsx');
  assert.match(panel, /\['min', 'shortest'\], \['centre', 'centre to centre'\], \['max', 'largest'\]/);
  assert.match(panel, /\['xy', 'XY plane'\], \['yz', 'YZ plane'\], \['zx', 'ZX plane'\]/);
});

// Audit PF-062 (2026-12-08): dual dimensions and fractional inches on labels; value boxes stay decimal.
test('dual dimensions and inch fractions', async () => {
  const { inchFraction, lengthShown, lengthValue } = await import('./src/format.js');
  const { displayFor } = await import('./src/documentSettings.js');
  const { defaultValues } = await import('./src/settings.js');
  assert.equal(inchFraction(1.375, 16), '1 3/8'); assert.equal(inchFraction(0.5, 8), '1/2'); assert.equal(inchFraction(2.999, 8), '3'); assert.equal(inchFraction(-0.25, 4), '-1/4');
  assert.equal(lengthShown(0.0254, { units: 'mm', decimals: 1 }), lengthValue(0.0254, { units: 'mm', decimals: 1 }), 'no dual, no fractions: as before');
  assert.equal(lengthShown(0.0254, { units: 'mm', decimals: 1, dual: 'in', fractions: 0 }), '25.4 mm [1 in]');
  assert.equal(lengthShown(0.034925, { units: 'in', decimals: 3, fractions: 16 }), '1 3/8 in');
  assert.equal(lengthShown(0.034925, { units: 'in', decimals: 3, fractions: 16, dual: 'mm' }), '1 3/8 in [34.925 mm]');
  const defaults = displayFor(null, defaultValues());
  assert.equal(defaults.dual, ''); assert.equal(defaults.fractions, 0);
  assert.equal(displayFor(null, { ...defaultValues(), 'design.dualUnits': 'in', 'design.inchFractions': '8' }).fractions, 8);
  assert.match(source('./src/sketch/sketchModel.js'), /lengthShown\(value, display\)/);
  assert.match(source('./src/ThreeWireframe.jsx'), /const showLength = metres => lengthShown\(/);
});

// Audit PF-030 (2026-12-08): new installs open tool panels at the left beside the Browser; saved settings keep the side they had.
test('PF-030: panel side defaults to left, older saved settings stay on the right', async () => {
  const { loadValues, saveValues, defaultValues, BY_ID } = await import('./src/settings.js');
  const store = (data = {}) => ({ data, getItem(k) { return this.data[k] ?? null; }, setItem(k, v) { this.data[k] = v; } });
  assert.equal(BY_ID.get('layout.panelSide').default, 'left');
  assert.equal(loadValues(store())['layout.panelSide'], 'left');                                   // new install
  const old = store({ 'mt-studio.settings.v1': JSON.stringify({ version: 1, values: { 'appearance.theme': 'dark' } }) });
  assert.equal(loadValues(old)['layout.panelSide'], 'right');                                      // had the old default
  const chose = store({ 'mt-studio.settings.v1': JSON.stringify({ version: 1, values: { 'layout.panelSide': 'left' } }) });
  assert.equal(loadValues(chose)['layout.panelSide'], 'left');
  const kept = store(); saveValues({ ...defaultValues(), 'layout.panelSide': 'right' }, kept);
  assert.equal(loadValues(kept)['layout.panelSide'], 'right');                                     // a kept right is written, not lost
  assert.match(source('src/styles.css'), /\.pref-panel-left \.modal-backdrop\.module-dock \{ place-items:start start; \}/);
});

// Audit PF-038 (2026-12-08): Coordinate system feature on the Reference tab; Measure and Mass properties read in it; Export writes from it.
test('PF-038: coordinate system button, Relative to in analyses and export', async () => {
  const { COMMAND_TABS } = await import('./src/commandMap.js').catch(() => ({}));
  assert.match(source('src/commandMap.js'), /label: 'Coordinate system', icon: 'Move3d', class: 'Geometry\.Operations\.CoordinateSystem'/);
  const { requestOptions, FRAME_KINDS } = await import('./src/analysisPanelModel.js');
  assert.deepEqual(FRAME_KINDS, ['measure', 'mass']);
  assert.equal(requestOptions('mass', { relativeTo: 'base' }).relativeTo, 'base');
  assert.equal(requestOptions('mass', {}).relativeTo, undefined);
  assert.equal(requestOptions('draft', { relativeTo: 'base', pull: [0, 0, 1] }).relativeTo, undefined);
  assert.match(source('src/AnalysisPanel.jsx'), /aria-label="Relative to"/);
  const { exportRequest } = await import('./src/exchangeModel.js');
  assert.deepEqual(exportRequest({ format: 'step', frame: ' base ' }).options, { frame: 'base' });
  assert.deepEqual(exportRequest({ format: 'stl', unit: 'mm', frame: 'base' }).options, { unit: 'mm', frame: 'base' });
  assert.equal(exportRequest({ format: 'step' }).options, undefined);
  void COMMAND_TABS;
});

// Audit PF-037 (2026-12-08): the Plane button lists AutoPlane, the plane worked out from 1 to 3 references.
test('PF-037: Plane from picks (AutoPlane) is in the Plane button', () => {
  const text = source('src/commandMap.js');
  assert.match(text, /label: 'Plane from picks', icon: 'Layers', group: 'Plane', kind: 'From 1 to 3 picks', class: 'Geometry\.Planes\.AutoPlane'/);
  assert.ok(text.indexOf("label: 'Offset plane'") < text.indexOf("label: 'Plane from picks'"), 'Offset plane stays the main button');
});

// Audit PF-060 (2026-12-08): up to three section cuts, typed places, and the cuts saved with named views.
test('PF-060: section cuts: more planes, typed offsets, kept with saved views', async () => {
  const THREE = await import('three');
  const sv = await import('./src/sectionView.js');
  const box = new THREE.Box3(new THREE.Vector3(0, 0, -0.05), new THREE.Vector3(0.1, 0.02, 0));   // scene box: model x 0..0.1, y 0..0.05, z 0..0.02
  assert.ok(Math.abs(sv.sectionAt('x', 0.25, box) - 0.025) < 1e-12);
  assert.ok(Math.abs(sv.positionAt('y', 0.04, box) - 0.8) < 1e-12);
  assert.equal(sv.positionAt('z', 5, box), 1);
  assert.ok(Math.abs(sv.positionForOffset(sv.customOffset(0.7, box), box) - 0.7) < 1e-12);
  const state = { active: true, axis: 'y', position: 0.3, flip: false, plane: null, extra: [] };
  assert.deepEqual(sv.nextExtra(state), { axis: 'x', position: 0.5, flip: false });
  const two = { ...state, extra: [{ axis: 'x', position: 0.5, flip: false }, { axis: 'z', position: 0.1, flip: true }] };
  assert.equal(sv.nextExtra(two), null);
  const saved = sv.sectionForView(two);
  assert.deepEqual(sv.sectionFromView(saved), { active: true, plane: null, axis: 'y', position: 0.3, flip: false, extra: two.extra });
  assert.equal(sv.sectionForView({ active: false }), null);
  assert.deepEqual(sv.sectionFromView(null), { active: false, plane: null, extra: [] });
  const face = sv.sectionFromView({ plane: { origin: [0, 0, 0], normal: [0, 1, 0] }, position: 0.6, extra: [{ axis: 'q' }] });
  assert.equal(face.plane.normal[1], 1); assert.deepEqual(face.extra, []);
  const text = source('src/ThreeWireframe.jsx');
  assert.match(text, /section:sectionForView\(section\.get\(\)\)/);
  assert.match(text, /if\(next\.section!==undefined\)\{section\.set\(sectionFromView\(next\.section\)\)/);
  assert.match(text, /<SectionPanel state=\{sectionState\}/);
  const { saveView, readViews, renameView } = await import('./src/namedViews.js');
  const store = { data: {}, getItem(k) { return this.data[k] ?? null; }, setItem(k, v) { this.data[k] = v; } };
  saveView('A.mt', 'Cut', { position: [1, 0, 0], target: [0, 0, 0], section: saved }, store);
  renameView('A.mt', 'Cut', 'Cut 2', store);
  assert.deepEqual(readViews('A.mt', store).find(row => row.name === 'Cut 2').section, saved);
  saveView('A.mt', 'Old', { position: [1, 0, 0], target: [0, 0, 0] }, store);
  assert.ok(!('section' in readViews('A.mt', store).find(row => row.name === 'Old')));
});

// Audit PF-036 (2026-12-08): a re-anchored pick arrives as a `module: text` warning (mtstudio/studio/reanchor_warnings.py), and the
// Browser marks that feature's row with it (a warning, not a failure).
test('PF-036: a re-anchored pick marks its feature row as a warning', async () => {
  const { moduleProblems } = await import('./src/browserColours.js');
  const text = 'press: a picked face moved after the change and was found again by its shape and place; check that it still picks the one you meant, or pick it again';
  const problems = moduleProblems([{ name: 'press' }, { name: 'plate' }], [text], 'A.mt', '');
  assert.equal(problems.get('press')?.level, 'warning');
  assert.match(problems.get('press')?.message, /found again/);
  assert.equal(problems.get('plate'), undefined);
});

// Audit PF-031 (2026-12-08): the live preview can be switched off, and its wait grows on a model whose preview is slow.
test('PF-031: preview switch and a wait that follows the last preview', async () => {
  const policy = await import('./src/previewPolicy.js');
  assert.equal(policy.previewDelay(0), 600);
  assert.equal(policy.previewDelay(1.2), 1200);
  assert.equal(policy.previewDelay(9), 2500);
  policy.notePreviewSeconds(1.5); assert.equal(policy.previewDelay(), 1500);
  policy.notePreviewSeconds(Number.NaN); assert.equal(policy.lastPreviewSeconds(), 1.5);
  assert.equal(policy.livePreviewOn({}), true);
  assert.equal(policy.livePreviewOn({ 'design.livePreview': false }), false);
  const { BY_ID } = await import('./src/settings.js');
  assert.equal(BY_ID.get('design.livePreview').default, true);
  const form = source('src/ModuleForm.jsx');
  assert.match(form, /busy \|\| !previewOn\) \{ if \(visible\) busyPreview\(false\); return undefined; \}/);
  assert.match(form, /\}, previewDelay\(\)\);/);
  assert.match(form, /notePreviewSeconds\(\(performance\.now\(\) - began\) \/ 1000\)/);
  assert.match(form, /className="module-preview-toggle"/);
});
