// Round 3 of the design-tools audit (2026-12-09): the feature-UI rows closed from "Done (partly)".
// Run: node --test test-feature-ui-r3.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

const source = path => readFileSync(new URL(path, import.meta.url), 'utf8');

// Round 3 PF-030 (2026-12-09): a flyout feature tree in the 3D view while the feature panel covers the Browser.
test('the flyout tree shows only when a panel is open and the Browser rows cannot be clicked', async () => {
  const { flyoutNeeded, flyoutPlace, flyoutRows, overlapArea } = await import('./src/flyoutTree.js');
  const panel = { left: 10, top: 10, right: 350, bottom: 600 }, browser = { left: 10, top: 10, right: 240, bottom: 500 };
  assert.equal(overlapArea(panel, browser), 230 * 490);
  assert.equal(flyoutNeeded({ panelOpen: false, panel, browser, rowsShown: true }), false, 'no panel, no flyout');
  assert.equal(flyoutNeeded({ panelOpen: true, panel, browser, rowsShown: true }), true, 'the panel lies over the Browser');
  const beside = { left: 252, top: 10, right: 592, bottom: 600 };
  assert.equal(flyoutNeeded({ panelOpen: true, panel: beside, browser, rowsShown: true }), false, 'beside the Browser: its rows are there to click');
  assert.equal(flyoutNeeded({ panelOpen: true, panel: beside, browser, rowsShown: false }), true, 'the Browser closed: no rows on screen');
  assert.equal(flyoutNeeded({ panelOpen: true, panel: beside, browser: null, rowsShown: false }), true, 'no Browser at all');
  assert.deepEqual(flyoutRows([{ name: 'box', class: 'Geometry.Solids.Box' }, { name: 'old', class: 'X', suppressed: true }]), [{ name: 'box', kind: 'Box' }]);
  assert.deepEqual(flyoutPlace(panel, { left: 0, top: 0, right: 1200, bottom: 800 }), { left: 358, top: 10 });
  assert.equal(flyoutPlace({ left: 10, top: 10, right: 1100, bottom: 600 }, { left: 0, top: 0, right: 1200, bottom: 800 }).left, 10, 'no room at the right: the left edge');
  const fly = source('./src/FlyoutTree.jsx');
  assert.match(fly, /new CustomEvent\('mt-object-picked', \{ detail: \{ module: row\.name \} \}\)/, 'a click picks, as a Browser row does');
  assert.match(source('./src/featurePicking.js'), /new CustomEvent\('mt-feature-panel'/);
  assert.match(source('./src/ThreeWireframe.jsx'), /<div className="feature-slot" \/>\r?\n\s+\{moduleTools && <FlyoutTree modules=\{moduleTools\.modules\}/);
});

// Round 3 PF-031 (2026-12-09): while a feature is edited, its panel's preview builds the model only up to it (server: edit_rollback.py,
// tests/test_edit_rollback.py); OK builds the whole model.
test('an Edit panel preview asks /edit to build only up to the edited feature', async () => {
  const { editRollbackTo, buildUptoFor, setEditRollback, editRollbackFor } = await import('./src/editRollback.js');
  const modules = [{ name: 'box', class: 'Geometry.Solids.Box' }, { name: 'XY2', class: 'Geometry.Planes.OffsetPlane' }, { name: 'shell', class: 'Geometry.Operations.Shell' }, { name: 'fillet', class: 'Geometry.Operations.FilletEdges' }];
  assert.equal(editRollbackTo({ editing: modules[0], modules }), 'box');
  assert.equal(editRollbackTo({ editing: modules[3], modules }), null, 'the last feature: nothing after it to leave out');
  assert.equal(editRollbackTo({ editing: modules[1], modules }), null, 'a plane is no step of the History');
  assert.equal(editRollbackTo({ editing: modules[0], modules, on: false }), null, 'the preference off');
  assert.equal(editRollbackTo({ editing: modules[2], modules, marker: 'shell' }), null, 'already at the roll-back bar');
  assert.equal(editRollbackTo({ editing: modules[0], modules, marker: 'shell' }), 'box');
  setEditRollback('a.mt', 'box');
  assert.equal(editRollbackFor('a.mt'), 'box');
  assert.equal(buildUptoFor('a.mt', { group: 'preview-1', final: false }), 'box', 'a panel preview');
  assert.equal(buildUptoFor('a.mt', { group: 'preview-1', final: true }), null, 'its OK builds everything');
  assert.equal(buildUptoFor('a.mt', {}), null, 'a typed edit builds everything');
  setEditRollback('a.mt', null);
  assert.equal(buildUptoFor('a.mt', { group: 'preview-1' }), null);
  assert.match(source('./src/useModelEditing.js'), /\.\.\.\(upto \? \{ build_upto: upto \} : \{\}\)/);
  assert.match(source('./src/BrowserTree.jsx'), /setEditRollback\(rollPath, name\);\r?\n\s+return \(\) => setEditRollback\(rollPath, null\);/);
  assert.match(source('./src/settings.js'), /define\('design\.previewFeatureOnly'/);
});

// Round 3 PF-062 (2026-12-09): dual units and inch fractions in inputs (a fraction typed, the line under a feature panel's length) and in Inspect.
test('fractions typed in inputs, the second unit under them and in Inspect', async () => {
  const { fractionLength, lengthEcho, lengthLabel, parseLength } = await import('./src/format.js');
  assert.equal(fractionLength('1 3/8 in'), '1.375 in');
  assert.equal(fractionLength('1-3/8"'), '1.375 in');
  assert.equal(fractionLength('-3/8 in'), '-0.375 in');
  assert.equal(fractionLength('5/16', 'in'), '0.3125 in', 'a bare fraction is in the document unit');
  assert.equal(fractionLength('12 mm'), null);
  assert.equal(fractionLength('inputs.width / 2'), null, 'an expression is left alone');
  assert.ok(Math.abs(parseLength('1 3/8 in') - 0.034925) < 1e-12);
  const { withUnit } = await import('./src/moduleCommands.js');
  assert.equal(withUnit('1 3/8 in', 'Length', 'mm'), '1.375 in', 'a feature panel sends the decimal MT reads');
  assert.equal(withUnit('12', 'Length', 'mm'), '12 mm');
  assert.equal(lengthEcho('34.925 mm', { units: 'mm', decimals: 3, dual: 'in', fractions: 8 }), '= 34.925 mm [1 3/8 in]');
  assert.equal(lengthEcho('34.925 mm', { units: 'mm', decimals: 3 }), null, 'nothing asked for: no line');
  assert.equal(lengthEcho('inputs.width', { units: 'mm', decimals: 3, dual: 'in' }), null);
  assert.equal(lengthLabel(0.0254, 'mm', 2, { dual: 'in', fractions: 0 }), '25.40 mm [1 in]');
  assert.equal(lengthLabel(0.034925, 'in', 3, { fractions: 8 }), '1 3/8 in');
  const { propertyRows, interferenceRows, stabilityRows } = await import('./src/inspectReport.js');
  const rows = Object.fromEntries(propertyRows({ mass_properties: { parts: 1, total_volume_m3: 1e-6, bounds_m: [0, 0, 0, 0.0254, 0.0508, 0.0762], centre_of_volume_m: [0.0127, 0.0254, 0.0381] } }, 'mm', 2, 'kg', { dual: 'in' }));
  assert.equal(rows['Size (x × y × z)'], '25.40 × 50.80 × 76.20 mm [1.00 × 2.00 × 3.00 in]');
  assert.equal(rows['Centre of volume'], '12.70, 25.40, 38.10 mm [0.50, 1.00, 1.50 in]');
  assert.equal(interferenceRows({ interference: { pairs_checked: 1, candidate_pairs: 1, too_close: [{ a: 'a', b: 'b', distance_m: 0.0254 }] } }, 'mm', 1, { dual: 'in' }).rows[0].amount, '25.4 mm [1 in]');
  assert.equal(Object.fromEntries(stabilityRows({ by_mass: false, footprint: [[0, 0]], contact_points: 1, margin_m: 0.0254, inside: true, tip_angle_deg: 10 }, 'mm', 1, 'deg', 'kg', { dual: 'in' }))['Margin to the nearest edge'], '25.4 mm [1 in]');
  assert.equal(propertyRows({ mass_properties: { parts: 1, total_volume_m3: 1e-6, bounds_m: [0, 0, 0, 0.0254, 0.0508, 0.0762] } }, 'mm', 2)[2][1], '25.40 × 50.80 × 76.20 mm', 'no second unit asked for: as before');
  const form = source('./src/ModuleForm.jsx');
  assert.match(form, /lengthEcho\(text, \{ units, decimals, dual, fractions \}\)/);
  assert.match(source('./src/InspectDialog.jsx'), /propertyRows\(report, units, decimals, massUnit, display\)/);
});

// Round 3 PF-055 (2026-12-09): the sketch dimension labels in the 3D view can be picked (a Dimensions selection filter); a click on one opens
// the sketch's dimensions as pills to edit.
test('dimension labels in the 3D view are pickable, under their own selection filter', async () => {
  globalThis.window ??= { dispatchEvent() {}, addEventListener() {}, removeEventListener() {} };
  const { labelHit } = await import('./src/sketchOverlay.js');
  const labels = [{ id: 'a', x: 100, y: 100, w: 60, h: 22 }, { id: 'b', x: 140, y: 104, w: 60, h: 22 }, { id: 'c', x: 300, y: 300, w: 60, h: 22, behind: true }];
  assert.equal(labelHit(labels, 105, 101).id, 'a', 'two boxes hold it: the nearer middle');
  assert.equal(labelHit(labels, 160, 110).id, 'b');
  assert.equal(labelHit(labels, 100, 130), null, 'below the box');
  assert.equal(labelHit(labels, 300, 300), null, 'behind the camera');
  const { featurePillRows } = await import('./src/instant3d.js');
  const sketch = { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'Origin.XY', entities: '["line l1 0 0 40mm 0", "circle c1 0 0 5mm", "dim distance p1 p2 #0", "dim radius c1 #1"]', dimensions: '[40 mm, inputs.r]' } };
  assert.deepEqual(featurePillRows(sketch, [], [sketch]).map(row => row.kind), ['sketch', 'sketch'], 'a sketch label clicked: its own dimensions');
  const { REFERENCE_FILTERS } = await import('./src/selectFilters.js');
  assert.ok(REFERENCE_FILTERS.some(([setting]) => setting === 'select.dimensions'));
  assert.match(source('./src/settings.js'), /define\('select\.dimensions'/);
  assert.match(source('./src/commandMap.js'), /action: 'setting:select\.dimensions'/);
  const overlay = source('./src/sketchOverlay.js');
  assert.match(overlay, /getValues\(\)\['select\.dimensions'\] === false/);
  assert.match(overlay, /new CustomEvent\('mt-feature-dimensions', \{ detail: \{ module: label\.userData\.sketch/);
});

// Round 3 PF-037 (2026-12-09): Plane from picks has a constraint choice per pick and a plane count (kernel: tests/test_p14_model_options.py
// Automatic, tests/test_auto_plane_constraints.py).
test('Plane from picks: one constraint per pick, written as MT words', async () => {
  const { readConstraints, writeConstraints, constraintNote, PLANE_CONSTRAINTS } = await import('./src/planeConstraints.js');
  assert.deepEqual(PLANE_CONSTRAINTS.map(([word]) => word), ['auto', 'coincident', 'parallel', 'perpendicular', 'angle', 'offset', 'mid']);
  assert.deepEqual(readConstraints('', 2), ['auto', 'auto']);
  assert.deepEqual(readConstraints('["offset"]', 3), ['offset', 'auto', 'auto']);
  assert.deepEqual(readConstraints('["parallel", "bogus", "mid"]', 2), ['parallel', 'auto'], 'one per pick; an unknown word reads as auto');
  assert.equal(writeConstraints(['parallel', 'coincident']), '["parallel", "coincident"]');
  assert.equal(writeConstraints(['offset', 'auto', 'auto']), '["offset"]');
  assert.equal(writeConstraints(['auto', 'auto']), '', 'untouched: nothing written, the plane is worked out as before');
  assert.match(constraintNote(['offset']), /distance/);
  assert.match(constraintNote(['mid', 'auto']), /two picks marked mid/);
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/03Planes/AutoPlane.mt', import.meta.url), 'utf8');
  for (const line of ['parameter List<String> constraints default [];', 'parameter Integer count domain [1, 32] default 1;', 'output List<Plane> planes;']) assert.ok(mt.includes(line), line);
  assert.match(source('./src/ModuleForm.jsx'), /module\.class === 'Geometry\.Planes\.AutoPlane' && row\.name === 'constraints'/);
});

// Round 3 PF-057 (2026-12-09): a freeze bar in the Browser (server: document.freeze.set, tests/test_freeze_bar.py).
test('the freeze bar: rows down to it are frozen, the menu moves or removes it', async () => {
  const { frozenNames, freezeItems, freezeCommand } = await import('./src/freezeBar.js');
  const modules = [{ name: 'origin' }, { name: 'sketch1' }, { name: 'old', suppressed: true }, { name: 'boss' }, { name: 'fillet' }];
  assert.deepEqual([...frozenNames(modules, 'boss')], ['origin', 'sketch1', 'boss'], 'suppressed rows build nothing and are left out');
  assert.equal(frozenNames(modules, null).size, 0);
  assert.equal(frozenNames(modules, 'gone').size, 0, 'a bar on a feature that is gone freezes nothing');
  assert.deepEqual(freezeItems(modules[4], null).map(item => item.id), ['freezeHere']);
  assert.deepEqual(freezeItems(modules[3], 'boss').map(item => item.id), ['unfreeze'], 'the bar is under it already');
  assert.deepEqual(freezeItems(modules[4], 'boss').map(item => item.id), ['freezeHere', 'unfreeze']);
  assert.deepEqual(freezeCommand('freezeHere', modules[4]), ['document.freeze.set', { name: 'fillet' }]);
  assert.deepEqual(freezeCommand('unfreeze'), ['document.freeze.set', {}]);
  const tree = source('./src/BrowserTree.jsx');
  assert.match(tree, /className=\{`browser-freeze-bar[^`]*`\} role="slider"/);   // round 4: a slider now, dragged like the roll-back bar
  assert.match(tree, /\$\{frozen\.has\(module\.name\) \? ' browser-frozen' : ''\}/);
  assert.match(tree, /\.\.\.\(moduleTools \? freezeItems\(menu\.module, freezeAt\) : \[\]\)/);
});

// PF-057 round 4 (2026-12-09): the freeze bar is dragged like the roll-back bar; arrows, Home and End move it; above every row unfreezes.
test('the freeze bar drags to a row, steps with the keys and is drawn under the row the list shows', async () => {
  const { freezeTarget, freezeStep, freezeRow, freezeMove } = await import('./src/freezeBar.js');
  const modules = [{ name: 'origin' }, { name: 'sketch1' }, { name: 'old', suppressed: true }, { name: 'boss' }, { name: 'fillet' }];
  assert.equal(freezeTarget(modules, 'boss', true), 'boss', 'lower half of a row: under it');
  assert.equal(freezeTarget(modules, 'boss', false), 'sketch1', 'upper half: above it (the suppressed row skipped)');
  assert.equal(freezeTarget(modules, 'origin', false), null, 'above the first row: nothing frozen');
  assert.equal(freezeTarget(modules, null, false, { above: true }), null);
  assert.equal(freezeTarget(modules, null, true), 'fillet', 'past the last row: everything frozen');
  assert.equal(freezeTarget(modules, 'gone', true), null);
  assert.equal(freezeStep(modules, 'boss', 'ArrowUp'), 'sketch1');
  assert.equal(freezeStep(modules, 'boss', 'ArrowDown'), 'fillet');
  assert.equal(freezeStep(modules, 'origin', 'ArrowUp'), null);
  assert.equal(freezeStep(modules, null, 'ArrowDown'), 'origin');
  assert.equal(freezeStep(modules, 'boss', 'Home'), null);
  assert.equal(freezeStep(modules, null, 'End'), 'fillet');
  assert.equal(freezeRow(modules, 'boss', new Set(['boss', 'fillet'])), 'boss');
  assert.equal(freezeRow(modules, 'sketch1', new Set(['boss', 'fillet'])), '', 'a bar on a row the list does not show: at the top');
  assert.equal(freezeRow(modules, null, new Set(['boss'])), null);
  assert.equal(freezeMove('boss', 'boss'), null, 'not moved: nothing written');
  assert.deepEqual(freezeMove('boss', 'fillet'), ['document.freeze.set', { name: 'fillet' }]);
  assert.deepEqual(freezeMove('boss', null), ['document.freeze.set', {}]);
  const tree = source('./src/BrowserTree.jsx');
  assert.match(tree, /className=\{`browser-freeze-bar\$\{freezeDrag !== undefined \? ' dragging' : ''\}`\} role="slider"/);
  assert.match(tree, /onPointerDown=\{startFreezeDrag\} onKeyDown=\{freezeKey\}/);
  assert.match(tree, /pointRow\(rowsNow\(\), e\.clientY\); if \(hit\) next = freezeTarget\(modules, hit\.row, hit\.lower\)/, 'rows found as the roll-back bar finds them');
});
