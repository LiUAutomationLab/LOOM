import assert from 'node:assert/strict';
import { test } from 'node:test';
import { VIEW_PRESETS, deleteView, presetPose, readViews, saveView } from './src/namedViews.js';
import { filterCommands, libraryCommands, scoreCommand } from './src/commandSearch.js';
import { SHORTCUTS, shortcutAction } from './src/shortcuts.js';
import { readFileSync } from 'node:fs';

function fakeStorage(seed = {}) {
  const map = new Map(Object.entries(seed));
  return { getItem: k => map.has(k) ? map.get(k) : null, setItem: (k, v) => { map.set(k, String(v)); }, removeItem: k => { map.delete(k); } };
}
const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-9);

test('view presets look at the target from the right side (Z up in the model, Y up in the scene)', () => {
  const origin = [0, 0, 0];
  assert.ok(near(presetPose('front', origin, 10).position, [0, 0, 10]));    // model -Y is scene +Z
  assert.ok(near(presetPose('right', origin, 10).position, [10, 0, 0]));
  assert.ok(near(presetPose('top', origin, 10).position, [0, 10, 0]));      // model +Z is scene +Y
  assert.ok(near(presetPose('bottom', origin, 2).position, [0, -2, 0]));
  assert.equal(presetPose('nope', origin, 1), null);
  const iso = presetPose('iso', [1, 2, 3], 5);
  assert.ok(near(iso.target, [1, 2, 3]));
  assert.ok(Math.abs(Math.hypot(...iso.position.map((v, i) => v - [1, 2, 3][i])) - 5) < 1e-9);
  assert.equal(new Set(VIEW_PRESETS.map(row => row.id)).size, VIEW_PRESETS.length);
});

test('named views save, replace by name, delete, and survive bad storage', () => {
  const storage = fakeStorage(), pose = { position: [1, 2, 3], target: [0, 0, 0] };
  assert.deepEqual(readViews('a.mt', storage), []);
  saveView('a.mt', '  Detail  ', pose, storage);
  saveView('a.mt', 'Detail', { position: [4, 5, 6], target: [0, 0, 0] }, storage);
  saveView('b.mt', 'Other', pose, storage);
  assert.deepEqual(readViews('a.mt', storage).map(row => [row.name, row.position]), [['Detail', [4, 5, 6]]]);
  assert.equal(readViews('b.mt', storage).length, 1);
  saveView('a.mt', '', pose, storage); saveView('a.mt', 'x', { position: [NaN, 0, 0], target: [0, 0, 0] }, storage);
  assert.equal(readViews('a.mt', storage).length, 1);
  assert.deepEqual(deleteView('a.mt', 'Detail', storage), []);
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  assert.deepEqual(readViews('a.mt', broken), []);
  assert.doesNotThrow(() => saveView('a.mt', 'x', pose, broken));
  assert.deepEqual(readViews('a.mt', fakeStorage({ 'mt-studio.views.v1:a.mt': 'not json' })), []);
});

test('command search needs every word and prefers word starts in the label', () => {
  const commands = [
    { id: '1', label: 'Fit view', keywords: 'camera zoom' }, { id: '2', label: 'Front view', keywords: 'camera' },
    { id: '3', label: 'Open Bicycle', group: 'User Library / Bicycle', keywords: 'User Library/Bicycle/Bicycle.mt' },
    { id: '4', label: 'Open WeldedFrameDemo', group: 'User Library / CadTools' },
  ];
  assert.equal(scoreCommand('zzz', commands[0]), 0);
  assert.deepEqual(filterCommands(commands, 'view').map(c => c.id).sort(), ['1', '2']);
  assert.deepEqual(filterCommands(commands, 'open cad').map(c => c.id), ['4']);
  assert.deepEqual(filterCommands(commands, 'camera front').map(c => c.id), ['2']);
  assert.equal(filterCommands(commands, '').length, 4);
  let opened = null;
  const lib = libraryCommands(['User Library/CadTools/WeldedFrameDemo.mt'], path => { opened = path; });
  assert.equal(lib[0].label, 'Open WeldedFrameDemo');
  lib[0].run();
  assert.equal(opened, 'User Library/CadTools/WeldedFrameDemo.mt');
});

test('shortcuts: Ctrl+K anywhere, plain keys only outside text fields, no clashes', () => {
  const key = (k, extra = {}) => ({ key: k, target: { tagName: 'DIV' }, ...extra });
  assert.equal(shortcutAction(key('k', { ctrlKey: true })), 'palette');
  assert.equal(shortcutAction(key('K', { metaKey: true, target: { tagName: 'INPUT' } })), 'palette');
  assert.equal(shortcutAction(key('F6')), 'fit');
  assert.equal(shortcutAction(key('f')), null);                                   // F is Fillet now, and only when the command map supplies it
  assert.equal(shortcutAction(key('f'), { f: 'insert:Geometry.Operations.FilletEdges' }), 'insert:Geometry.Operations.FilletEdges');
  assert.equal(shortcutAction(key('F2')), 'rename-module');
  assert.equal(shortcutAction(key('Delete')), 'delete-module');
  assert.equal(shortcutAction(key('F', { shiftKey: true }), { f: 'x' }), null);
  assert.equal(shortcutAction(key('3')), 'view:top');
  assert.equal(shortcutAction(key('?')), 'shortcuts');
  assert.equal(shortcutAction(key('f', { target: { tagName: 'TEXTAREA' } })), null);
  assert.equal(shortcutAction(key('f', { ctrlKey: true })), null);
  assert.equal(shortcutAction(key('x')), null);
  assert.equal(new Set(SHORTCUTS.map(row => row.keys)).size, SHORTCUTS.length);
});

test('the CADToolsExample stand and two of its parts are offered as start-screen samples', () => {
  const source = readFileSync(new URL('./src/StartScreen.jsx', import.meta.url), 'utf8');
  for (const name of ['CADToolsExample', 'Parts/Made/SheetMetalBracket', 'Parts/Made/WeldedStand']) assert.ok(source.includes(`User Library/CADToolsExample/${name}.mt`), name);
});

import { bodiesLabel, browserSections } from './src/browserTree.js';

test('browser tree lists bodies with visibility, build features with state, parameters and views', () => {
  const groups = [{ key: 'a:solid', label: 'solid', count: 1, solids: 1 }, { key: 'b:wall', label: 'wall', count: 4, solids: 4 }, { key: 'c:profile', label: 'profile', count: 1, solids: 0 }];
  const steps = groups.map((g, index) => ({ ...g, index }));
  const tree = browserSections({ groups, hidden: new Set(['b:wall']), steps, position: 1,
    parameters: [{ name: 'length', type: 'Length' }, { type: 'Real' }], savedViews: [{ name: 'Detail' }] });
  assert.equal(tree.bodyCount, 5);
  assert.deepEqual(tree.bodies.map(b => b.visible), [true, false]);   // solids only, as the status bar counts them
  assert.deepEqual(tree.shapes.map(b => b.label), ['profile']);   // a profile, a point or a plane is no body: it is listed under Reference
  assert.deepEqual(tree.features.map(f => f.state), ['built', 'pending', 'pending']);
  assert.deepEqual(tree.parameters, [{ name: 'length', type: 'Length' }]);   // rows without a name are dropped
  assert.ok(tree.views.presets.some(v => v.id === 'iso'));
  assert.deepEqual(tree.views.saved, ['Detail']);
  assert.equal(browserSections().bodyCount, 0);
  assert.equal(bodiesLabel(1), '1 body');
  assert.equal(bodiesLabel(0), '0 bodies');
});

import { changedBindings, missingRequired, moduleMenu, needsBypass, shortClass } from './src/moduleCommands.js';

test('module commands: only changed bindings are sent, cleared ones become null', () => {
  const original = { solid: 'rounded.solid', thickness: 'inputs.wall', open: '"top"' };
  assert.deepEqual(changedBindings(original, { ...original }), {});
  assert.deepEqual(changedBindings(original, { ...original, thickness: ' 0.004 m ' }), { thickness: '0.004 m' });
  assert.deepEqual(changedBindings(original, { ...original, open: '' }), { open: null });
  assert.deepEqual(changedBindings({}, { radius: '0.001 m', selector: '' }), { radius: '0.001 m' });   // empty and unbound: nothing to send
  assert.equal(shortClass('Geometry.Operations.ShellSolid'), 'ShellSolid');
  assert.equal(shortClass(null), '');
});

test('module form blocks empty required inputs; menu depends on suppression; bypass is detected', () => {
  const info = { parameters: [{ name: 'solid', required: true, default: null }, { name: 'thickness', required: false, default: '0.002 m' }, { name: 'open', required: true, default: '"top"' }] };
  assert.deepEqual(missingRequired(info, { solid: '', thickness: '' }), ['solid']);
  assert.deepEqual(missingRequired(info, { solid: 'a.solid' }), []);
  assert.deepEqual(missingRequired(null, {}), []);
  const joint = { parameters: [{ name: 'solid', required: true, default: null, unless: 'solids' }, { name: 'solids', required: false, default: '[]' }] };
  assert.deepEqual(missingRequired(joint, { solids: 'frame.solids' }), []);      // `required unless solids`: either one will do
  assert.deepEqual(missingRequired(joint, {}), ['solid']);
  assert.deepEqual(moduleMenu({ suppressed: false }).map(row => row.id), ['edit', 'rename', 'suppress', 'delete']);
  assert.deepEqual(moduleMenu({ suppressed: true }).map(row => row.id), ['unsuppress', 'rename', 'delete']);
  assert.ok(needsBypass("Cannot suppress 'tray': used by drilled. Suppress those first, or pass bypass: true to feed them its input instead"));
  assert.ok(!needsBypass('Fillet failed'));
});

import { hexNumber, nextTheme, readTheme, resolveTheme, saveTheme, sceneColors } from './src/theme.js';

test('theme: preference cycles, resolves against the OS, persists, survives bad storage', () => {
  assert.deepEqual(['system', 'light', 'dark', 'warm'].map(nextTheme), ['light', 'dark', 'warm', 'system']);
  assert.equal(resolveTheme('warm', false), 'dark');   // the warm theme is the dark theme in other colours
  assert.equal(resolveTheme('system', true), 'dark');
  assert.equal(resolveTheme('system', false), 'light');
  assert.equal(resolveTheme('light', true), 'light');
  const storage = fakeStorage();
  assert.equal(readTheme(storage), 'system');
  saveTheme('dark', storage); saveTheme('purple', storage);
  assert.equal(readTheme(storage), 'dark');
  assert.equal(readTheme(fakeStorage({ 'mt-studio.theme.v1': 'nonsense' })), 'system');
  const broken = { getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); } };
  assert.equal(readTheme(broken), 'system');
  assert.doesNotThrow(() => saveTheme('light', broken));
});

test('theme: scene colours come from CSS variables with safe fallbacks', () => {
  assert.equal(hexNumber('#0f1416', 0), 0x0f1416);
  assert.equal(hexNumber(' #F7F9F9 ', 0), 0xf7f9f9);
  assert.equal(hexNumber('rgb(1,2,3)', 7), 7);
  const style = { getPropertyValue: name => ({ '--scene-bg': ' #0f1416', '--scene-grid-a': '#34403f' })[name] || '' };
  assert.deepEqual(sceneColors(style), { background: 0x0f1416, gridA: 0x34403f, gridB: 0xdce9e4 });
});

test('stylesheet: every colour is a variable with a dark value, and shadows keep literals', async () => {
  const { readFileSync } = await import('node:fs');
  const css = readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');
  const lightBlock = css.slice(css.indexOf('color-scheme: light;'), css.indexOf(':root[data-theme="dark"]'));
  const light = new Set([...lightBlock.matchAll(/^  (--c[0-9a-f]+(?:a\d\d)?): /gm)].map(m => m[1]));
  assert.ok(light.size > 100);
  const darkBlock = css.slice(css.indexOf(':root[data-theme="dark"]'), css.indexOf('@media (prefers-color-scheme: dark)'));
  for (const name of light) assert.ok(darkBlock.includes(`  ${name}: `), `${name} has no dark value`);
  assert.ok(css.includes('@media (prefers-color-scheme: dark)') && css.includes(':root:not([data-theme="light"])'));
  const used = new Set([...css.matchAll(/var\((--c[0-9a-f]+(?:a\d\d)?)\)/g)].map(m => m[1]));
  for (const name of used) assert.ok(light.has(name), `${name} is used but not defined`);
});

import { configurationChanges, deleteConfiguration, readConfigurations, saveConfiguration, snapshotValues, sweepRowText } from './src/configurations.js';

test('configurations: snapshot, save by name, apply only differences, delete, bad storage', () => {
  const storage = fakeStorage();
  const parameters = [{ name: 'wall', default: '0.003 m' }, { name: 'length', default: '0.12 m' }, { name: 'req', default: null }];
  assert.deepEqual(snapshotValues(parameters), { wall: '0.003 m', length: '0.12 m' });
  saveConfiguration('a.mt', ' Thin ', parameters, storage);
  saveConfiguration('a.mt', 'Thin', [{ name: 'wall', default: '0.002 m' }], storage);   // same name replaces
  saveConfiguration('a.mt', '', parameters, storage); saveConfiguration('a.mt', 'Empty', [], storage);
  assert.deepEqual(readConfigurations('a.mt', storage).map(c => [c.name, c.values]), [['Thin', { wall: '0.002 m' }]]);
  const [thin] = readConfigurations('a.mt', storage);
  assert.deepEqual(configurationChanges(thin, parameters), { wall: '0.002 m' });
  assert.deepEqual(configurationChanges(thin, [{ name: 'wall', default: '0.002 m' }]), {});
  assert.deepEqual(configurationChanges(thin, [{ name: 'other', default: '1' }]), {});     // a removed parameter is skipped
  assert.deepEqual(deleteConfiguration('a.mt', 'Thin', storage), []);
  const broken = { getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); } };
  assert.deepEqual(readConfigurations('a.mt', broken), []);
  assert.doesNotThrow(() => saveConfiguration('a.mt', 'x', parameters, broken));
});

test('sweep rows read as one line each', () => {
  assert.deepEqual(sweepRowText({ ok: false, error: 'Shell failed' }), { status: 'fails', detail: 'Shell failed' });
  assert.deepEqual(sweepRowText({ ok: true, volume: 0.000152512, size: [0.12, 0.08, 0.04] }), { status: 'ok', detail: '0.0001525 m³ · 0.12 × 0.08 × 0.04 m' });
  assert.equal(sweepRowText({ ok: true, volume: 1 }).detail, '1 m³');
});

import { ORIGIN_CHOICES, choicesFor, parseRawCommand, pickedValue, ribbonGroups, suggestionsFor } from './src/moduleCommands.js';

test('ribbon groups follow library order; suggestions match by type and skip suppressed modules', () => {
  const catalog = [
    { class: 'Geometry.Operations.ShellSolid', name: 'ShellSolid', group: 'Operations', order: 7, outputs: [{ name: 'solid', type: 'Solid' }] },
    { class: 'Geometry.Solids.Box', name: 'Box', group: 'Solids', order: 6, outputs: [{ name: 'solid', type: 'Solid' }] },
    { class: 'Geometry.Solids.Cone', name: 'Cone', group: 'Solids', order: 6, outputs: [{ name: 'solid', type: 'Solid' }] },
  ];
  assert.deepEqual(ribbonGroups(catalog).map(g => [g.name, g.classes.length]), [['Solids', 2], ['Operations', 1]]);
  const modules = [{ name: 'block', class: 'Geometry.Solids.Box' }, { name: 'old', class: 'Geometry.Solids.Cone', suppressed: true }, { name: 'x', class: null }];
  const parameters = [{ name: 'wall', type: 'Length' }];
  const own = suggestionsFor(modules, catalog, parameters).filter(item => !item.text.startsWith('Origin.'));
  assert.deepEqual(own, [{ text: 'block.solid', type: 'Solid', from: 'Geometry.Solids.Box' }, { text: 'inputs.wall', type: 'Length' }]);
  assert.deepEqual(suggestionsFor(), ORIGIN_CHOICES);   // the built-in origin is offered for every model
  assert.deepEqual(ORIGIN_CHOICES.map(item => item.text), ['Origin.O', 'Origin.X', 'Origin.Y', 'Origin.Z', 'Origin.YZ', 'Origin.XZ', 'Origin.XY']);
  // a click on a module in the 3D view fills the field with its output of the field's type
  assert.equal(pickedValue('block', 'Solid', suggestionsFor(modules, catalog, parameters)), 'block.solid');
  assert.equal(pickedValue('block', 'Line', suggestionsFor(modules, catalog, parameters)), null);
  // a list field (Union's Tools) gathers the clicked solids
  const rows = [{ text: 'boss.solid', type: 'Solid' }, { text: 'rib.solid', type: 'Solid' }];
  assert.equal(pickedValue('boss', 'List<Solid>', rows), '[boss.solid]');
  assert.equal(pickedValue('rib', 'List<Solid>', rows, '[boss.solid]'), '[boss.solid, rib.solid]');
  assert.equal(pickedValue('rib', 'List<Solid>', rows, '[boss.solid, rib.solid]'), '[boss.solid, rib.solid]');
  assert.equal(pickedValue('nothing', 'List<Solid>', rows), null);
  const withAxis = [{ name: 'origin', class: 'P' }, { name: 'z_axis_end', class: 'P' }];
  const points = suggestionsFor(withAxis, [{ class: 'P', outputs: [{ name: 'point', type: 'Point' }] }], []).map(item => item.text);
  assert.deepEqual(points, [...ORIGIN_CHOICES.map(item => item.text), 'origin.point']);   // the axis end point is not offered
});

test('raw commands typed into the palette parse id and JSON, and reject anything else', () => {
  assert.deepEqual(parseRawCommand('module.suppress {"name": "tray", "bypass": true}'), { command: 'module.suppress', params: { name: 'tray', bypass: true } });
  assert.deepEqual(parseRawCommand('  parameter.list  '), { command: 'parameter.list', params: {} });
  assert.equal(parseRawCommand('module.edit {bad json}'), null);
  assert.equal(parseRawCommand('open shell'), null);
  assert.equal(parseRawCommand(''), null);
});

import { driveExpression, driveInfo, pickArrowFor, directionHintFor, lengthSign } from './src/moduleCommands.js';

test('direction hint: plane-and-length features show their growth arrow; only Extrude is reversed by a negative length', () => {
  assert.deepEqual(directionHintFor('Geometry.Solids.ExtrudeClosedProfile'), { plane: 'plane', length: 'distance', signed: true });
  assert.deepEqual(directionHintFor('Geometry.Solids.Rib'), { plane: 'plane', length: 'depth', signed: false });
  assert.equal(directionHintFor('Geometry.Solids.Box'), null);
  assert.equal(directionHintFor(undefined), null);
  assert.equal(lengthSign('-5 mm'), -1);
  assert.equal(lengthSign('10 mm'), 1);
  assert.equal(lengthSign(''), 1);
  assert.equal(lengthSign('inputs.lift', [{ name: 'lift', default: '-2 mm' }]), -1);   // a parameter's value decides
  assert.equal(lengthSign('lift', [{ name: 'lift', default: '3 mm' }]), 1);
  assert.equal(lengthSign('inputs.unknown', []), 1);
});

test('pick arrow: only the flange classes draw a bend arrow, and only for their at points', () => {
  for (const cls of ['EdgeFlange', 'MiterFlange', 'Hem', 'Jog']) assert.equal(pickArrowFor(`Geometry.SheetMetal.${cls}`, 'at'), 'flange');
  assert.equal(pickArrowFor('Geometry.SheetMetal.EdgeFlange', 'sheet'), null);
  assert.equal(pickArrowFor('Geometry.SheetMetal.Vent', 'at'), null);   // a vent is centred on a point: no direction to show
  assert.equal(pickArrowFor('Geometry.Operations.FilletEdges', 'at'), null);
  assert.equal(pickArrowFor(undefined, 'at'), null);
});


test('joint drive: only parameters read by a mate module get a slider, with a range from their unit', () => {
  const modules = [{ name: 'mated', class: 'Geometry.Assembly.MateSolid' }, { name: 'block', class: 'Geometry.Solids.Box' }];
  const spin = driveInfo({ name: 'spin', type: 'Angle', default: '0 deg', users: ['mated'] }, modules);
  assert.deepEqual([spin.min, spin.max, spin.step, spin.unit, spin.value, spin.joints], [-180, 180, 1, 'deg', 0, ['mated']]);
  const slide = driveInfo({ name: 'slide', type: 'Length', default: '0.05 m', users: ['mated', 'block'] }, modules);
  assert.deepEqual([slide.min, slide.max, slide.joints], [-0.1, 0.1, ['mated']]);
  assert.equal(driveInfo({ name: 'size', type: 'Length', default: '1 m', users: ['block'] }, modules), null);
  assert.equal(driveInfo({ name: 'x', type: 'Real', default: 'a + b', users: ['mated'] }, modules), null);   // an expression is not a number to drag
  assert.equal(driveInfo({ name: 'x', type: 'Real', default: '1', users: [] }, modules), null);
  // a plain rotation is a hinge when a parameter drives its angle, as Motion reads it: a robot arm drawn that way had no joint to drive (audit ROB-001)
  const arm = [{ name: 'link_1', class: 'Geometry.Operations.RotateSolid' }, { name: 'block', class: 'Geometry.Solids.Box' }];
  assert.deepEqual(driveInfo({ name: 'q1', type: 'Angle', default: '30 deg', users: ['link_1'] }, arm).joints, ['link_1']);
  assert.equal(driveInfo({ name: 'pivotHeight', type: 'Length', default: '0.2 m', users: ['link_1'] }, arm), null, 'a length that only places the rotation is not a joint');
  // a typed joint's stops narrow the slider (converted to the parameter's unit); no stops leave the usual span
  const stops = [{ name: 'hinge', class: 'Geometry.Joints.RevoluteJoint', bindings: { angle: 'inputs.swing', angleMin: '0 deg', angleMax: '1.5707963 rad' } },
    { name: 'drawer', class: 'Geometry.Joints.SliderJoint', bindings: { offset: 'pull', offsetMin: '0 mm', offsetMax: '10 cm' } },
    { name: 'plain', class: 'Geometry.Joints.RevoluteJoint', bindings: { angle: 'turn' } }];
  const swing = driveInfo({ name: 'swing', type: 'Angle', default: '30 deg', users: ['hinge'] }, stops);
  assert.deepEqual([swing.min, Number(swing.max.toFixed(3))], [0, 90]);   // 1.5707963 rad in degrees
  const rad = driveInfo({ name: 'swing', type: 'Angle', default: '0.5 rad', users: ['hinge'] }, stops);
  assert.deepEqual([rad.min, Number(rad.max.toFixed(4))], [0, 1.5708]);
  const pull = driveInfo({ name: 'pull', type: 'Length', default: '0.02 m', users: ['drawer'] }, stops);
  assert.deepEqual([pull.min, pull.max], [0, 0.1]);   // 10 cm, in metres
  const turn = driveInfo({ name: 'turn', type: 'Angle', default: '0 deg', users: ['plain'] }, stops);
  assert.deepEqual([turn.min, turn.max], [-180, 180]);
  const explode = driveInfo({ name: 'open', type: 'Real', default: '0.5', users: ['burst'] }, [{ name: 'burst', class: 'Geometry.Assembly.ExplodeSolids' }]);
  assert.ok(explode && explode.min < 0 && explode.max > 0);
  assert.equal(driveExpression(12.3456789, 'deg'), '12.3457 deg');
  assert.equal(driveExpression(3, ''), '3');
});

import { COMMAND_TABS, buildRibbon, commandKeys, contextTabs, prefillBindings } from './src/commandMap.js';

const entry = (cls, inputs = [], outputs = [{ name: 'solid', type: 'Solid' }]) => ({ class: cls, summary: 's', inputs, outputs });

test('command map: keys are unique single letters; unknown classes and empty panels are dropped', () => {
  const keys = COMMAND_TABS.flatMap(t => t.panels.flatMap(p => p.commands)).filter(c => c.key).map(c => c.key);
  assert.equal(new Set(keys).size, keys.length);
  assert.ok(keys.every(k => /^[a-z]$/.test(k)));
  assert.ok(!keys.some(k => '1234'.includes(k)));
  const catalog = [entry('Geometry.Solids.Box'), entry('Geometry.Operations.FilletEdges')];
  const ribbon = buildRibbon(catalog);
  // Reference (geometry) holds only library classes since Audit X-003 (its 3D sketch is the Sketch tab's), so with none of them in the catalog it drops
  assert.deepEqual(ribbon.map(t => t.id), ['sketch', 'model', 'assemble', 'insert', 'drawing_check', 'inspect', 'an_check', 'an_surface', 'model_check', 'manage', 'whatif', 'view', 'threads', 'drilling', 'sheetmetal', 'weldments', 'pipes', 'cables', 'plastic', 'make', 'doc_all', 'doc_standards', 'drawing', 'doc_reports', 'doc_changes', 'doc_messages', 'doc_manuals', 'doc_presentations', 'learn', 'sim_statics', 'an_thermal', 'sim_kinematics', 'sim_motion', 'sim_flow', 'prod_build', 'prod_prepare', 'prod_cut', 'prod_machine', 'prod_print', 'prod_decals', 'prod_packaging', 'robo_robot', 'robo_kin', 'robo_manip', 'robo_program', 'robo_nav', 'robo_control', 'robo_sense', 'robo_twin', 'robo_learn', 'ag_agents', 'ag_trial', 'ag_assist', 'ag_brief', 'ag_versions', 'ag_diagrams', 'ag_feedback', 'ag_act', 'opt_study', 'opt_run', 'opt_results']);   // tabs of unknown classes drop; action-only panels stay
  assert.deepEqual(ribbon[1].panels.map(p => p.label), ['Make', 'Change', 'Check', 'Set up']);   // Arrange and Reference are empty without their classes in the catalog, so they drop; Check and Set up hold actions (Measure, Parameters, Study)
  assert.deepEqual(ribbon[1].panels[1].commands.map(c => c.label), ['Fillet']);
  assert.equal(ribbon[1].panels[1].commands[0].entry.class, 'Geometry.Operations.FilletEdges');
  assert.deepEqual(commandKeys(catalog), { b: 'insert:Geometry.Solids.Box', f: 'insert:Geometry.Operations.FilletEdges', k: 'sketch:new', p: 'parameters' });
  assert.deepEqual(buildRibbon([]).map(t => t.id), ['sketch', 'model', 'assemble', 'insert', 'drawing_check', 'inspect', 'an_check', 'an_surface', 'model_check', 'manage', 'whatif', 'view', 'threads', 'drilling', 'sheetmetal', 'weldments', 'pipes', 'cables', 'plastic', 'make', 'doc_all', 'doc_standards', 'drawing', 'doc_reports', 'doc_changes', 'doc_messages', 'doc_manuals', 'doc_presentations', 'learn', 'sim_statics', 'an_thermal', 'sim_kinematics', 'sim_motion', 'sim_flow', 'prod_build', 'prod_prepare', 'prod_cut', 'prod_machine', 'prod_print', 'prod_decals', 'prod_packaging', 'robo_robot', 'robo_kin', 'robo_manip', 'robo_program', 'robo_nav', 'robo_control', 'robo_sense', 'robo_twin', 'robo_learn', 'ag_agents', 'ag_trial', 'ag_assist', 'ag_brief', 'ag_versions', 'ag_diagrams', 'ag_feedback', 'ag_act', 'opt_study', 'opt_run', 'opt_results']);   // without a catalog only the action commands remain
});

test('command map: context tabs follow the modules on screen; every mapped class has an icon', async () => {
  const modules = [{ name: 'a', class: 'Geometry.Solids.Box' }, { name: 'b', class: 'Geometry.SheetMetal.SheetMetalFlange' }, { name: 'c', class: 'Geometry.Solids.RectBeam', suppressed: true }];
  assert.deepEqual(contextTabs(modules), ['sheetmetal']);
  assert.deepEqual(contextTabs([]), []);
  const { readFileSync } = await import('node:fs');
  const ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  for (const command of COMMAND_TABS.flatMap(t => t.panels.flatMap(p => p.commands))) assert.ok(new RegExp(String.raw`\b${command.icon}\b`).test(ribbon.split('const ICONS')[0]), `${command.label}: icon ${command.icon} is not imported`);
});

test('prefill: required inputs take the newest matching outputs, one each, never parameters', () => {
  const suggestions = [{ text: 'block.solid', type: 'Solid' }, { text: 'tray.solid', type: 'Solid' }, { text: 'line.line', type: 'Line' }, { text: 'inputs.wall', type: 'Length' }];
  const union = entry('Geometry.Boolean.BooleanUnion', [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }]);
  assert.deepEqual(prefillBindings(union, suggestions), { target: 'block.solid', tool: 'tray.solid' });   // the earlier body is the target, the newest the tool (hand build item 40)
  const hole = entry('Geometry.Operations.HoleSolid', [{ name: 'solid', type: 'Solid', required: true }, { name: 'diameter', type: 'Length', required: false }]);
  assert.deepEqual(prefillBindings(hole, suggestions), { solid: 'tray.solid' });
  const three = entry('x', [{ name: 'a', type: 'Solid', required: true }, { name: 'b', type: 'Solid', required: true }, { name: 'c', type: 'Solid', required: true }]);
  assert.deepEqual(prefillBindings(three, suggestions), { a: 'tray.solid', b: 'block.solid' });   // none left for c
  assert.deepEqual(prefillBindings(null, suggestions), {});
  assert.deepEqual(prefillBindings(hole, []), {});
});

import { COMMAND_TABS as ALL_TABS, WORKSPACES, workspaceOf, workspaceTabs } from './src/commandMap.js';
test('workspaces cover every ribbon tab once, and unknown tabs show everywhere', () => {
  const placed = WORKSPACES.flatMap(space => space.tabs);   // every tab in one workspace (Fabricate was merged into Design)
  assert.equal(new Set(placed).size, placed.length);
  assert.ok(WORKSPACES.find(space => space.id === 'design').tabs.includes('assemble'));
  assert.deepEqual(WORKSPACES.find(space => space.id === 'design').optional, ['sheetmetal', 'weldments', 'plastic', 'threads', 'drilling', 'pipes', 'cables']);
  assert.equal(workspaceOf('sketch'), 'design');
  for (const tab of ALL_TABS) assert.ok(workspaceOf(tab.id), `${tab.id} belongs to a workspace`);
  const tabs = [{ id: 'model' }, { id: 'inspect' }, { id: 'newcontext' }];
  assert.deepEqual(workspaceTabs('design', tabs).map(t => t.id), ['model', 'newcontext']);
  assert.deepEqual(workspaceTabs('analysis', tabs).map(t => t.id), ['inspect', 'newcontext']);
});

test('an input with fixed values is a drop-down: declared string choices (quoted as MT) and Boolean', () => {
  assert.deepEqual(choicesFor({ type: 'String', domain: { options: ['top', 'bottom'] } }), [{ value: '"top"', label: 'top' }, { value: '"bottom"', label: 'bottom' }]);
  assert.deepEqual(choicesFor({ type: 'Boolean', domain: null }).map(choice => choice.value), ['true', 'false']);
  assert.equal(choicesFor({ type: 'Length', domain: { min: '1 m', max: '2 m' } }), null);   // a range stays a text box
  assert.equal(choicesFor({ type: 'String', domain: null }), null);                         // free text such as an edge selector
});

test('a generated model file is recognised from its descriptor, comments ignored', async () => {
  const { generatedByOf, generatedNotice } = await import('./src/generatedFile.js');
  assert.equal(generatedByOf('MT A {\n  descriptor { generatedBy "tools/models/gen_bicycle.py"; version "0.1"; }\n}'), 'tools/models/gen_bicycle.py');
  assert.equal(generatedByOf('MT A {\n  // descriptor { generatedBy "x.py"; }\n  descriptor { version "0.1"; }\n}'), '');
  assert.equal(generatedByOf(''), '');
  assert.match(generatedNotice('tools/models/gen_bicycle.py'), /next run of that script/);
});

test('a workspace shows its tabs in its own order, so Review opens on Model check and not on an empty drawing page', () => {
  for (const space of WORKSPACES) assert.deepEqual(workspaceTabs(space.id, ALL_TABS).map(tab => tab.id).filter(id => space.tabs.includes(id)), space.tabs, space.id);
  assert.equal(workspaceTabs('review', ALL_TABS)[0].id, 'model_check');
  assert.equal(workspaceTabs('analysis', ALL_TABS)[0].id, 'inspect');
  const order = WORKSPACES.map(space => space.id);
  assert.deepEqual(order.slice(order.indexOf('design'), order.indexOf('design') + 4), ['design', 'analysis', 'review', 'simulation']);
});

test('every other Review tab leaves the drawing page, and tells the next ribbon which tab it is on', () => {
  const app = readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8'), ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  assert.match(app, /REVIEW_TABS = WORKSPACES\.find\(item => item\.id === 'review'\)\.tabs\.filter\(id => id !== 'drawing_check'\)/);
  assert.match(app, /window\.mtRibbonNext = next;/);
  assert.match(ribbon, /useState\(\(\) => initialTab \|\| askedTab\(home, window\.mtRibbonNext, WORKSPACES\) \|\| 'sketch'\)/);
});

test('a page with a ribbon of its own opens on the tab its button was on, if that tab is one of its own (audit ROB-006)', async () => {
  const { askedTab } = await import('./src/ribbonTabs.js');
  assert.equal(askedTab(undefined, 'robo_twin', WORKSPACES), 'robo_twin');   // a model's ribbon takes any tab
  assert.equal(askedTab('robotics', 'robo_twin', WORKSPACES), 'robo_twin');   // UR monitor opened from Digital twin stays on it
  assert.equal(askedTab('robotics', 'robo_sense', WORKSPACES), 'robo_sense');   // Camera opened from Sensing
  assert.equal(askedTab('robotics', 'sketch', WORKSPACES), null);   // not a Robotics tab: the page opens on its first
  assert.equal(askedTab('review', 'robo_twin', WORKSPACES), null);
  assert.equal(askedTab('robotics', null, WORKSPACES), null);
});
