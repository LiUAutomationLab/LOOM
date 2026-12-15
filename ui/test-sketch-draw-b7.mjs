// Sketch drawing tools, relations and snaps: design tools audit batch 7 (2026-12-08).
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { BADGE_DWELL_MS, POINTER_RELATION, badgeWidth, pointerBadge } from './src/sketch/sketchPointerBadge.js';
import { POINTER_LABELS } from './src/sketch/sketchInput.js';
import { RELATION_ICONS } from './src/sketch/sketchRelationIcons.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

// Audit SK-029 (2026-12-08)
test('SK-029: the pointer badge is the relation icon, its words only after a rest', () => {
  for (const kind of Object.keys(POINTER_LABELS)) if (kind !== 'midpoint') assert.ok(pointerBadge(kind)?.icon, `no badge icon for ${kind}`);
  for (const [kind, relation] of Object.entries(POINTER_RELATION)) assert.ok(RELATION_ICONS[relation], `${kind} -> ${relation} has no relation icon`);
  assert.equal(pointerBadge('point').icon, RELATION_ICONS.coincident, 'a point snap shows the coincident icon it will add');
  const badge = pointerBadge('edge');
  assert.equal(badgeWidth(badge, false), 22, 'closed: the icon alone');
  assert.ok(badgeWidth(badge, true) > 60, 'open: the icon and its words');
  assert.ok(BADGE_DWELL_MS >= 300 && BADGE_DWELL_MS <= 1000);
  assert.equal(pointerBadge(null), null);
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(editor.includes('<PointerBadge'), 'the editor draws the badge component');
  assert.ok(!editor.includes('POINTER_ICONS'), 'no unicode glyph badge left');
});

// Audit SK-063 (2026-12-08)
test('SK-063: the badge says Ctrl makes no relation, and shows it when Ctrl is held', () => {
  assert.equal(pointerBadge('edge', { drawing: true }).hint, 'Ctrl: no relation');
  assert.equal(pointerBadge('angle', { drawing: true }).hint, null, 'a snap that makes no relation has no Ctrl hint');
  assert.equal(pointerBadge('edge', { drawing: false }).hint, null, 'not while picking for a relation tool');
  const held = pointerBadge(null, { noAuto: true, drawing: true });
  assert.equal(held.kind, 'noauto'); assert.equal(held.now, true, 'the words show at once');
  assert.match(held.text, /no relation/);
});

// Audit SK-066 (2026-12-08)
import { lineArcCue, lineArcGlyph, tangentSource } from './src/sketch/sketchLineArc.js';
import { readSketch } from './src/sketch/sketchModel.js';
test('SK-066: an arc cue shows at the chain end once the line-to-arc switch is ready', () => {
  const model = readSketch(['point p1 0 0', 'point p2 0.02 0', 'line L1 p1 p2']);
  assert.equal(tangentSource(model, 'p2')?.name, 'L1');
  assert.equal(tangentSource(model, 'nope'), null);
  const draft = { start: { name: 'p2' } };
  assert.equal(lineArcCue({ tool: 'line', draft, away: false, gap: 80, canArc: true }), null, 'not before the pointer has moved away');
  assert.deepEqual(lineArcCue({ tool: 'line', draft, away: true, gap: 80, canArc: true }), { to: 'arc', near: false });
  assert.deepEqual(lineArcCue({ tool: 'line', draft, away: true, gap: 12, canArc: true }), { to: 'arc', near: true });
  assert.equal(lineArcCue({ tool: 'line', draft, away: true, gap: 12, canArc: false }), null, 'no line or arc ends there');
  assert.equal(lineArcCue({ tool: 'line', draft: { ...draft, arcMode: true }, away: false, gap: 50, canArc: true }).to, 'line', 'in arc mode the cue offers the line back');
  assert.equal(lineArcCue({ tool: 'arc', draft, away: true, gap: 5, canArc: true }), null);
  assert.match(lineArcGlyph('arc', 0, 0), /A8 8/);
  assert.ok(source('sketch/SketchEditor.jsx').includes('lineArcCue('), 'the editor draws the cue');
});

// Audit SK-072 and SK-074 (2026-12-08)
import { BY_ID } from './src/settings.js';
import { QUICK_SNAPS, SNAP_STRIP_ICONS, legacySketchPrefs, snapChanges, snapSettingId, snapsOffFrom } from './src/sketch/sketchSnaps.js';
test('SK-072: the snaps are Preferences, shown as a strip in the view bar', () => {
  for (const [id] of QUICK_SNAPS) { const row = BY_ID.get(snapSettingId(id)); assert.ok(row, `no setting for ${id}`); assert.equal(row.default, true); assert.equal(row.scope, 'profile'); assert.ok(SNAP_STRIP_ICONS[id], `no strip icon for ${id}`); }
  assert.deepEqual([...snapsOffFrom({ 'sketch.snap.angle': false, 'sketch.snap.edge': true })], ['angle']);
  assert.deepEqual(snapChanges({ 'sketch.snap.angle': false }, new Set(['body'])), [['sketch.snap.angle', true], ['sketch.snap.body', false]]);
  const store = new Map([['mt-sketch-snaps-off', '["length","nonsense"]'], ['mt-sketch-palette', '{"grid":true,"inferenceRadius":12}']]);
  const storage = { getItem: key => store.get(key) ?? null, setItem: (key, value) => store.set(key, value), removeItem: key => store.delete(key) };
  assert.deepEqual(legacySketchPrefs(storage, { 'sketch.inferenceRadius': 7 }), [['sketch.snap.length', false], ['sketch.inferenceRadius', 12]], 'what the browser kept becomes the settings');
  assert.equal(store.has('mt-sketch-snaps-off'), false); assert.equal(JSON.parse(store.get('mt-sketch-palette')).inferenceRadius, undefined);
  assert.deepEqual(legacySketchPrefs(storage, {}), [], 'only once');
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(editor.includes('<SnapStrip />'), 'the strip is in the view bar');
  assert.ok(!editor.includes("setItem('mt-sketch-snaps-off'"), 'the snaps are no longer kept in the browser alone');
});
test('SK-074: the inference radius is a Preference, not a Properties field', () => {
  const row = BY_ID.get('sketch.inferenceRadius');
  assert.equal(row.page, 'design'); assert.equal(row.default, 7); assert.equal(row.min, 1); assert.equal(row.max, 48);
  assert.ok(!source('sketch/SketchProperties.jsx').includes('Inference radius'), 'gone from the Properties panel');
});

// Audit SK-033 (2026-12-08)
import { COMMAND_TABS } from './src/commandMap.js';
import { usableCommands } from './src/ribbonLayout.js';
test('SK-033: while sketching the ribbon leaves off the commands that work outside a sketch, Spiral among them', () => {
  const all = COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands));
  const find = (label, cls) => all.find(command => command.label === label && (!cls || command.class === cls));
  assert.equal(find('Spiral', 'Geometry.Curves.Spiral').idle, true);
  for (const cls of ['Geometry.Curves.Polyline', 'Geometry.Curves.SplineCurve']) assert.ok(all.filter(command => command.class === cls).every(command => command.idle), `${cls} is not idle`);
  const sketchPanel = COMMAND_TABS.find(tab => tab.id === 'sketch').panels.flatMap(panel => panel.commands);
  const shown = usableCommands(sketchPanel, true).map(command => command.label);
  assert.ok(shown.includes('Finish') && !shown.includes('Offset plane') && !shown.includes('New sketch'), 'plane tools hidden, Finish kept');
  // before a sketch is open only what works is there: no grey drawing tools, and the commands that can begin a sketch (2026-12-13)
  const before = usableCommands(sketchPanel, false);
  assert.ok(before.every(command => !command.sketching || command.starts) && before.some(command => command.label === 'Insert DXF') && !before.some(command => command.label === 'Line'));
  assert.ok(source('Ribbon.jsx').includes('usableCommands(panel.commands, sketchMode.active)'));
});

// Audit SK-067 (2026-12-08)
import { SKETCH_FLYOUTS } from './src/sketch/sketchFlyouts.js';
import { groupCommands } from './src/ribbonMenu.js';
test('SK-067: the kinds of a sketch shape share one split button; no sketch command is on two tabs', () => {
  const sketch = COMMAND_TABS.find(tab => tab.id === 'sketch'), commands = sketch.panels.flatMap(panel => panel.commands);
  for (const [group, labels] of Object.entries(SKETCH_FLYOUTS)) for (const label of labels) assert.equal(commands.find(command => command.label === label)?.group, group, `${label} not in ${group}`);
  const draw = sketch.panels.find(panel => panel.label === 'Draw');
  assert.ok(groupCommands(draw.commands).length <= draw.commands.length - 25, 'the Draw panel has far fewer buttons than commands');
  const others = new Set(COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).filter(command => !command.sketching).map(command => command.action).filter(Boolean));
  for (const action of ['sketch:insert-dxf', 'sketch:insert-svg', 'sketch:edit-canvas']) assert.ok(!others.has(action), `${action} is on another tab too`);
  const existing = new Set(COMMAND_TABS.filter(tab => tab.id !== 'sketch').flatMap(tab => tab.panels.flatMap(panel => panel.commands.map(command => command.group))).filter(Boolean));
  for (const group of Object.keys(SKETCH_FLYOUTS)) assert.ok(!existing.has(group), `${group} is also a group on another tab`);
});

// Audit SK-064 and SK-065 (2026-12-08)
import { EXTRA_RELATIONS, applyExtraRelation, extraRelations } from './src/sketch/sketchDimKinds.js';
import { writeSketch, edgesOf as edgesOfModel } from './src/sketch/sketchModel.js';
import { contextItems } from './src/sketch/sketchMenus.js';
import { hasRelationIcon } from './src/sketch/sketchRelationIcons.js';
const ROWS = ['point c 0 0', 'point s 0.01 0', 'point e 0 0.01', 'arc k c s e', 'point d 0.03 0', 'circle q d 0.004', 'point a 0.02 0.02', 'point b 0.04 0.02', 'line l a b',
  'point f 0.02 -0.01', 'point g 0.02 0.03', 'line m f g', 'point x 0.021 0.019'];
const rowOf = (model, name) => edgesOfModel(model).find(edge => edge.name === name);
test('SK-065: Coradial and Intersection are offered for the right picks and write rules the solver has', () => {
  const model = readSketch(ROWS), arc = rowOf(model, 'k'), circle = rowOf(model, 'q'), l = rowOf(model, 'l'), m = rowOf(model, 'm');
  for (const name of ['coradial', 'intersection', 'equallength']) { assert.ok(EXTRA_RELATIONS.some(row => row.name === name)); assert.ok(hasRelationIcon(name), `no icon for ${name}`); }
  assert.ok(extraRelations([], [arc, circle]).includes('coradial'));
  const coradial = writeSketch(applyExtraRelation(model, 'coradial', [], [arc, circle])).join('\n');
  assert.match(coradial, /equal k q/); assert.ok(!/point d /.test(coradial), 'the centres were made one');
  assert.ok(extraRelations(['x'], [l, m]).includes('intersection'));
  assert.ok(!extraRelations(['a'], [l, rowOf(readSketch([...ROWS, 'line n a f']), 'n')]).includes('intersection'), 'an end both lines share is no crossing to hold');
  const crossing = writeSketch(applyExtraRelation(model, 'intersection', ['x'], [l, m]));
  assert.ok(crossing.includes('online x l') && crossing.includes('online x m'));
  const menu = contextItems({ target: { kind: 'edge', name: 'k', t: 'arc' }, points: [], edges: [arc, circle] });
  assert.ok(menu.find(item => item.id === 'add-relation').children.some(item => item.relation === 'coradial'), 'in the right-click menu too');
  assert.ok(source('sketch/SketchEditor.jsx').includes("EXTRA_RELATIONS.some(row => row.name === name)"), 'the menu runs them');
});
test('SK-064: Equal curve length holds a line and an arc to one length', () => {
  const model = readSketch(ROWS), arc = rowOf(model, 'k'), l = rowOf(model, 'l'), m = rowOf(model, 'm');
  assert.ok(extraRelations([], [arc, l]).includes('equallength'));
  assert.ok(!extraRelations([], [l, m]).includes('equallength'), 'two lines: Equal does it');
  const out = applyExtraRelation(model, 'equallength', [], [arc, l]);
  assert.ok(writeSketch(out).includes('equallength k l'));
  assert.ok(!writeSketch(removeEdges(out, 'l')).some(text => text.startsWith('equallength')), 'it goes with the line');
});
import { removeSelected } from './src/sketch/sketchModel.js';
const removeEdges = (model, name) => removeSelected(model, new Set([`e:${name}`]));

// Audit SK-034 (2026-12-08)
import { CLICK_TOOLS, virtualSharp } from './src/sketch/sketchTools.js';
test('SK-034: Virtual sharp puts a point where two lines would meet, held on both', () => {
  const model = readSketch(['point a 0 0', 'point b 0.02 0', 'line l a b', 'point c 0.03 0.01', 'point d 0.03 0.03', 'line m c d']);
  const out = virtualSharp(model, 'l', 'm'), text = writeSketch(out);
  const made = text.find(row => row.startsWith('point ') && !/^point [abcd] /.test(row));
  assert.ok(made, 'a new point'); const [, name, u, v] = made.split(/\s+/);
  assert.ok(Math.abs(parseFloat(u) - 30) < 1e-6 && Math.abs(parseFloat(v)) < 1e-6, `at the crossing: ${made}`);
  assert.ok(text.includes(`online ${name} l`) && text.includes(`online ${name} m`));
  assert.match(virtualSharp(readSketch(['point a 0 0', 'point b 0.02 0', 'line l a b', 'point c 0 0.01', 'point d 0.02 0.01', 'line m c d']), 'l', 'm').error, /parallel/);
  assert.deepEqual(CLICK_TOOLS.sharp.steps, ['line', 'line']);
  assert.ok(COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).some(command => command.action === 'sketch:sharp'), 'on the ribbon');
});

// Audit SK-031 (2026-12-08)
import { CONSTRUCTION_KEY, CONSTRUCTION_TOOLS, asConstruction, constructionNote } from './src/sketch/sketchToolPanel.js';
test('SK-031: a key switches drawing as construction for the next shapes, and the pointer takes the construction colour', () => {
  assert.equal(CONSTRUCTION_KEY, 'Shift+Q');
  assert.match(constructionNote(true), /next lines and curves are construction/);
  for (const tool of ['line', 'rect', 'circle', 'arc', 'polygon', 'slot', 'ellipse', 'spline']) assert.ok(CONSTRUCTION_TOOLS.includes(tool));
  const before = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b']), after = readSketch(['point a 0 0', 'point b 0.01 0', 'line l a b', 'point c 0 0.01', 'circle k c 0.005']);
  assert.deepEqual(writeSketch(asConstruction(before, after)).filter(text => text.startsWith('construction')), ['construction k'], 'only the new circle');
  const editor = source('sketch/SketchEditor.jsx'), css = source('sketch/sketch.css');
  assert.ok(editor.includes("name === 'draw-construction'") && editor.includes('constructionNote(on)'), 'the key map command runs the switch');
  assert.match(source('sketch/sketchKeys.js'), /\['draw-construction', 'Draw as construction', \['Shift\+Q'\]\]/, 'Shift+Q in the sketch key map (SK-030)');
  assert.ok(editor.includes('data-construction='), 'the editor marks the mode');
  assert.match(css, /\[data-construction="on"\] \{ --sk-tone/);
});

// Audit SK-068 (2026-12-08)
import { previousDirection, readLineAngle, relativeDegrees } from './src/sketch/sketchRelAngle.js';
import { liveReadout } from './src/sketch/sketchTyped.js';
test('SK-068: a typed line angle can be measured from the last line', () => {
  const model = readSketch(['point a 0 0', 'point b 0.02 0.02', 'line l a b']);
  const prev = previousDirection(model, 'b');
  assert.ok(Math.abs(prev[0] - Math.SQRT1_2) < 1e-9 && Math.abs(prev[1] - Math.SQRT1_2) < 1e-9);
  assert.equal(previousDirection(model, 'nothing'), null);
  const deg = row => row.angle * 180 / Math.PI;
  assert.ok(Math.abs(deg(readLineAngle('30')) - 30) < 1e-9, 'absolute by default');
  assert.ok(Math.abs(deg(readLineAngle('90', { relative: true, previous: prev })) - 135) < 1e-9, 'the switch: 90 turns left of the last line');
  assert.ok(Math.abs(deg(readLineAngle('r-45', { previous: prev }))) < 1e-9, 'r in front: relative for this line');
  assert.match(readLineAngle('r30').error, /no last line/);
  assert.match(readLineAngle('abc').error, /degrees/);
  assert.equal(readLineAngle('  ').angle, null);
  assert.ok(Math.abs(relativeDegrees([1, 0], [0, -1]) + 90) < 1e-9);
  assert.match(liveReadout('line', {}, { start: { at: [0, 0] }, relativeTo: [1, 0] }, [0, 0.01]), /90.*from the last line/);
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(source('sketch/TypedHud.jsx').includes('Angle from the last line') && source('sketch/sketchFinishTyped.js').includes('readLineAngle(second'), 'the switch in the box, used when the line is placed');      // the box moved out of the editor (audit SK-046)      // moved out of the editor (audit SK-046)
});

// Audit SK-071 (2026-12-08)
import { offsetStatement, offsetWords } from './src/sketch/sketchTools.js';
test('SK-071: Offset can make its copies construction and break the link', () => {
  assert.deepEqual(offsetWords({ copiesConstruction: true }), ['construction']);
  assert.deepEqual(offsetWords({ free: true, both: true }), ['symmetric', 'free']);
  const model = readSketch(['point a 0 0', 'point b 0.02 0', 'line l a b']);
  assert.match(writeSketch(offsetStatement(model, ['l'], '2mm', { copiesConstruction: true, free: true })).find(text => text.startsWith('offset')), / l free construction$/);
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(source('sketch/sketchP3Commands.js').includes("key: 'copies'") && source('sketch/sketchP3Commands.js').includes("key: 'free'"), 'both are boxes in the Offset dialog');      // moved out of the editor (audit SK-046)
});

// Audit SK-070 (2026-12-08)
import { chamferCut, cornerHolds, filletCorners } from './src/sketch/sketchCorners.js';
test('SK-070: chamfer preview, dimension each fillet, and the corner kept as a virtual sharp', () => {
  const model = readSketch(['point a 0.02 0', 'point p 0 0', 'point b 0 0.02', 'line l1 p a', 'line l2 p b']);
  const [[t1, t2]] = chamferCut(model, 'p', { d1: 0.002 });
  assert.ok(Math.abs(t1[0] - 0.002) < 1e-12 && Math.abs(t2[1] - 0.002) < 1e-12, 'equal distances along both lines');
  const [[, s2]] = chamferCut(model, 'p', { d1: 0.002, angle: 30 });
  assert.ok(Math.abs(s2[1] - 0.002 * Math.tan(Math.PI / 6)) < 1e-12, 'distance and angle');
  assert.deepEqual(chamferCut(model, 'p', { d1: 0.05 }), [], 'too long: no cut');
  const made = CLICK_TOOLS.chamfer.make(model, [{ point: 'p' }], { mode: 'equal' });
  assert.equal(made.ghost({ d: '3 mm' }).length, 1, 'the chamfer tool gives its preview');
  const square = readSketch(['point p1 0 0', 'point p2 0.02 0', 'point p3 0.02 0.02', 'point p4 0 0.02', 'line s1 p1 p2', 'line s2 p2 p3', 'line s3 p3 p4', 'line s4 p4 p1']);
  const shared = filletCorners(square, ['p2', 'p3'], 0.002, '2 mm'), each = filletCorners(square, ['p2', 'p3'], 0.002, '2 mm', { each: true });
  assert.equal(shared.model.dims.length, 1, 'one radius for both');
  assert.equal(each.model.dims.length, 2, 'Dimension each fillet: one each');
  const held = readSketch(['point a 0.02 0', 'point p 0 0', 'point b 0 0.02', 'line l1 p a', 'line l2 p b', 'dim dx O p #0'], ['5 mm']);
  assert.equal(cornerHolds(held, 'p'), 1);
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(source('sketch/DimPromptBox.jsx').includes('Dimension each fillet') && editor.includes('result.ghost ?') && source('sketch/sketchSubmitPrompt.js').includes('virtual sharp'));      // moved out of the editor (audit SK-046)
});

// Audit SK-032 (2026-12-08)
import { patternArrow, patternFields, patternText } from './src/sketch/sketchPatternFields.js';
test('SK-032: the Linear pattern box has fields for copies, spacing and angle, written back as its text', () => {
  assert.deepEqual(patternFields('3, 20, 0'), { count: 3, spacing: 20, angle: 0, count2: 1, spacing2: 0, angle2: 90, tail: '' });
  const two = patternFields('4, 0, 10, 2, 15, 0 reversed');
  assert.equal(two.angle, 90); assert.equal(two.spacing, 10); assert.equal(two.count2, 2); assert.equal(two.spacing2, 15); assert.equal(two.tail, 'reversed');
  assert.equal(patternFields('to p3, 20'), null, 'a typed form the fields cannot show');
  assert.equal(patternText({ ...patternFields('3, 20, 0'), angle: 90 }), '3, 0, 20');
  assert.equal(patternText({ ...patternFields('3, 20, 0'), count2: 2, spacing2: 10, angle2: 90 }), '3, 20, 0, 2, 0, 10');
  assert.equal(patternText(patternFields('5, 10, 10 centre')), '5, 10, 10 centre');
  assert.ok(readPattern(patternText({ count: 3, spacing: 25, angle: 30, count2: 1 })), 'the text it writes is one the pattern reads');
  const arrow = patternArrow([0, 0], 0.02, 0, p => [p[0] * 1000, -p[1] * 1000]);
  assert.deepEqual(arrow.to, [20, -0]); assert.equal(arrow.head.length, 2);
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(source('sketch/DimPromptBox.jsx').includes('<PatternFields') && editor.includes('<PatternArrows'));      // the box moved out of the editor (audit SK-046)
});
import { readPattern } from './src/sketch/sketchModel.js';

// Audit SK-035 (2026-12-08)
import { sketchPlaneChoices } from './src/sketchPlaneChoices.js';
import { sketchRowItems } from './src/sceneContext.js';
test('SK-035: Change Sketch Plane in the sketch row menu sets its plane binding', () => {
  const modules = [{ name: 'front', class: 'Geometry.Planes.OffsetPlane', bindings: { base: 'Origin.XY' } }, { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'Origin.XY' } },
    { name: 'mine', class: 'Geometry.Planes.PlaneThreePoints', bindings: { a: 'sk.points' } }];
  const choices = sketchPlaneChoices(modules, modules[1]);
  assert.deepEqual(choices.map(row => row.text), ['Origin.YZ', 'Origin.XZ', 'Origin.XY', 'front.plane'], 'origin planes and the file\'s planes, not one made from this sketch');
  assert.equal(choices.find(row => row.current).text, 'Origin.XY');
  const menu = sketchRowItems(modules[1], [], null, choices), change = menu.find(item => item.id === 'change-plane');
  const front = change.children.find(item => item.id === 'plane:front.plane');
  assert.deepEqual(front.run, { type: 'command', command: 'module.edit', params: { name: 'sk', bindings: { plane: 'front.plane' } } });
  assert.equal(change.children.find(item => item.id === 'plane:Origin.XY').disabled, true, 'the plane it is on');
  assert.ok(!sketchRowItems(modules[1]).some(item => item.id === 'change-plane'), 'no planes given: no item');
  assert.ok(source('BrowserTree.jsx').includes('sketchPlaneChoices(moduleTools.modules, menu.module)'));
});

// Audit SK-036 (2026-12-08)
import { WAKE_MAX, segmentUnder, wake, wakeOf, wokenUnder } from './src/sketch/sketchWake.js';
test('SK-036: hovering a model edge wakes its midpoint or a round edge\'s centre; woken points snap and line up', () => {
  const square = [[[0, 0], [0.01, 0]], [[0.01, 0], [0.02, 0]], [[0.02, 0], [0.02, 0.02]]];       // a straight edge brought in as two segments, then a corner
  assert.deepEqual(wakeOf(square, 1), { kind: 'midpoint', at: [0.01, 0] }, 'the middle of the whole straight run');
  const circle = Array.from({ length: 24 }, (_, i) => { const a = i * Math.PI / 12, b = (i + 1) * Math.PI / 12; return [[0.05 + 0.01 * Math.cos(a), 0.01 * Math.sin(a)], [0.05 + 0.01 * Math.cos(b), 0.01 * Math.sin(b)]]; });
  const round = wakeOf(circle, 5);
  assert.equal(round.kind, 'centre'); assert.ok(Math.abs(round.at[0] - 0.05) < 1e-9 && Math.abs(round.at[1]) < 1e-9);
  const toScreen = p => [p[0] * 1000, -p[1] * 1000];
  assert.equal(segmentUnder(square, 15, 2, toScreen), 1);
  let list = [];
  for (let i = 0; i < WAKE_MAX + 3; i++) list = wake(list, { kind: 'corner', at: [i, 0] });
  assert.equal(list.length, WAKE_MAX, 'only the most recent stay awake');
  assert.equal(wake(list, list[0]).length, WAKE_MAX, 'no repeats');
  assert.equal(wokenUnder([{ kind: 'centre', at: [0.05, 0] }], 52, 1, toScreen).kind, 'centre');
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(editor.includes('anchors.push(...woken.current.map') && editor.includes('wakeOf(bodySegments, index)'), 'woken points snap and give guides');
});

// Audit SK-069 (2026-12-08)
import { curvatureAt, curvatureComb, sketchCombs } from './src/sketch/sketchComb.js';
import { handlePull, reverseSpline, setSplineHandle } from './src/sketch/sketchTools.js';
test('SK-069: curvature comb, handle pull, Reverse spline', () => {
  // the comb: a quarter circle of radius 10 mm bends the same everywhere, a straight run gives no teeth
  const arc = Array.from({ length: 17 }, (_, i) => { const a = i * Math.PI / 32; return [0.01 * Math.cos(a), 0.01 * Math.sin(a)]; });
  assert.ok(Math.abs(curvatureAt(arc[3], arc[4], arc[5]) - 100) < 1, 'curvature 1/R');
  const comb = curvatureComb(arc, { length: 0.004 });
  assert.equal(comb.teeth.length, 15);
  const [foot, tip] = comb.teeth[7];
  assert.ok(Math.hypot(tip[0], tip[1]) > Math.hypot(foot[0], foot[1]), 'the teeth stand on the outside of the bend');
  assert.ok(Math.abs(Math.hypot(tip[0] - foot[0], tip[1] - foot[1]) - 0.004) < 1e-6, 'the tallest tooth is the length asked for');
  assert.equal(curvatureComb([[0, 0], [0.01, 0], [0.02, 0]]).teeth.length, 0);
  assert.deepEqual(sketchCombs({ s: arc, l: [[0, 0], [1, 0], [2, 0]] }, name => name === 's' ? 'spline' : 'line').map(c => c.name), ['s']);
  // the handle's pull is written only when it is not the plain 1, and read back
  const model = readSketch(['point a 0 0', 'point b 0.02 0.01', 'point c 0.04 0', 'spline s a b c']);
  const pulled = setSplineHandle(model, 's', 'a', 90, 2);
  assert.ok(writeSketch(pulled).includes('spline s a b c handle a 90 pull 2'));
  assert.ok(writeSketch(setSplineHandle(model, 's', 'a', 90, 1)).includes('spline s a b c handle a 90'), 'pull 1 is the plain handle');
  assert.match(setSplineHandle(model, 's', 'a', 90, 0).error, /above 0/);
  const again = readSketch(writeSketch(pulled));
  assert.deepEqual(again.items.find(item => item.name === 's').handles, [['a', '90', '2']]);
  // Reverse: the points run the other way and each handle turns half a turn, its pull kept
  const back = reverseSpline(pulled, 's').items.find(item => item.name === 's');
  assert.deepEqual(back.points, ['c', 'b', 'a']);
  assert.equal(back.handles[0][0], 'a');
  assert.equal(Number(back.handles[0][1]), -90); assert.equal(Number(back.handles[0][2]), 2);
  assert.match(reverseSpline(model, 'nope').error, /spline/);
  assert.ok(CLICK_TOOLS['spline-reverse'] && CLICK_TOOLS['spline-handle']);
  const turned = CLICK_TOOLS['spline-handle'].make(pulled, [{ point: 'a' }, { world: [0.01, 0] }]);
  assert.ok(writeSketch(turned).includes('spline s a b c handle a 0 pull 2'), 'a new direction keeps the pull');
  assert.ok(writeSketch(handlePull(pulled, 'a', '1.5')).includes('spline s a b c handle a 90 pull 1.5'));
  assert.match(handlePull(model, 'a', 2).error, /no tangent handle/);
  assert.ok(source('sketch/sketchP3Commands.js').includes("name === 'spline-handle-pull'"));      // moved out of the editor (audit SK-046)
  const commands = COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands));
  assert.ok(['sketch:comb', 'sketch:spline-reverse', 'sketch:spline-handle-pull'].every(action => commands.some(c => c.action === action)));
  assert.ok(SKETCH_FLYOUTS['Spline tools'].includes('Reverse spline') && SKETCH_FLYOUTS['Spline tools'].includes('Curvature comb'));
  assert.ok(source('sketch/sketchP3Commands.js').includes("name === 'comb'") && source('sketch/SketchEditor.jsx').includes('className="sk-comb"'));      // moved out of the editor (audit SK-046)
});

// Audit SK-052 (2026-12-08)
test('SK-052: drag steps ask for a quick answer, merged into the last full one; letting go asks for the full answer', () => {
  const editor = source('sketch/SketchEditor.jsx');
  assert.ok(editor.includes("...(quick && moving ? { quick: true } : {})"), 'a drag step sends quick');
  assert.ok(editor.includes('result.partial && old ? { ...old, ...result } : result'), 'a partial answer keeps the last full fields');
  assert.equal((source('sketch/sketchPointer.js').match(/solve\(moved, (targets|\{ \[name\]: \[u, w\] \}), panel !== 'inspect'\)/g) || []).length, 2, 'both drags are quick unless Inspect is open');      // moved out of the editor (audit SK-046)
  assert.ok(source('sketch/sketchPointer.js').includes('if (drag.current.last && !drag.current.held?.length) solve(...drag.current.last);'), 'the drag end settles');      // moved out of the editor (audit SK-046)
  assert.ok(editor.includes('queued.current = [current, moving, quick]'), 'a queued step keeps its kind');
});
