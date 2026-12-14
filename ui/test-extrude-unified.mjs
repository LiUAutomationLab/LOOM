// Audit PF-001, PF-002, PF-004 (2026-12-08): the ribbon's Extrude and Cut insert the one Extrude class (Geometry.Solids.Extrude), whose panel
// groups its rows into From, Direction 1, Direction 2, Draft and Thin feature; the older extrude and cut classes stay in the split-button menus.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { buildRibbon, insertBindings, guessedBindings } from './src/commandMap.js';
import { directionHintFor, pickOnlyFor } from './src/moduleCommands.js';
import { groupOfRow, groupOn, layoutRows, panelGroupsFor, rowShown, toggleRows, toggledValues } from './src/extrudeGroups.js';
const groupOfRowName = name => groupOfRow('Geometry.Solids.Extrude', name)?.id;

const EXTRUDE = 'Geometry.Solids.Extrude';
const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/06Solids/Extrude.mt', import.meta.url), 'utf8');
const params = [...mt.matchAll(/parameter (\S+) (\w+)([^;]*);/g)].map(([, type, name, rest]) => ({ name, type, required: /\brequired\b/.test(rest), default: /default (.+)$/.exec(rest.trim())?.[1]?.trim() ?? '' }));
const defaults = Object.fromEntries(params.map(row => [row.name, row.default]));
const valueOf = values => name => values[name] ?? defaults[name] ?? '';
const shownAll = (values, ticked) => params.map(row => row.name).filter(name => rowShown(EXTRUDE, name, valueOf(values), ticked));
const ALWAYS = ['alongAt', 'contours'];     // the direction click (PF-043, below) and the Selected contours clicks (PF-022) are always there
const shown = (values, ticked) => shownAll(values, ticked).filter(name => !ALWAYS.includes(name));

test('every row of the class is in a group or is one of the loose rows', () => {
  const grouped = panelGroupsFor(EXTRUDE).flatMap(group => group.rows);
  const loose = params.map(row => row.name).filter(name => !grouped.includes(name));
  assert.deepEqual(loose.sort(), ['operation', 'plane', 'profile', 'reverse', 'targets', 'thin'].sort());   // Reverse and Merge are the panel's own controls; thin is Thin's tick box
  assert.deepEqual(panelGroupsFor(EXTRUDE).map(group => group.label), ['From', 'Direction 1', 'Direction 2', 'Draft', 'Thin feature', 'Selected contours']);
  assert.deepEqual(toggleRows(EXTRUDE), ['thin']);
  assert.equal(panelGroupsFor('Geometry.Solids.ExtrudeClosedProfile'), null);      // other panels keep their plain list
});

test('a new Extrude shows a blind Direction 1 only; the end condition picks the rows it uses', () => {
  assert.deepEqual(shown({}), ['profile', 'plane', 'operation', 'targets', 'from', 'reverse', 'end', 'distance']);
  assert.deepEqual(shown({ end: '"up to face"' }).filter(name => !['profile', 'plane', 'operation', 'targets', 'from', 'reverse', 'end'].includes(name)), ['upTo', 'at', 'offset']);
  assert.deepEqual(shown({ end: '"through all"' }).slice(-2), ['end', 'upTo']);     // Audit PF-002: through all, no depth to type
  assert.ok(shown({ end: '"up to plane"' }).includes('toPlane'));
  assert.ok(shown({ end: '"up to vertex"' }).includes('vertex'));
  assert.ok(shown({ end: '"mid plane"' }).includes('distance'));
  assert.ok(shown({ from: '"offset"' }).includes('fromOffset'));
  assert.ok(shown({ from: '"plane"' }).includes('fromPlane'));
});

test('Direction 2, Draft and Thin are ticked on, and cleared back to the class defaults', () => {
  const [, , two, draft, thin] = panelGroupsFor(EXTRUDE);
  assert.equal(groupOn(two, valueOf({})), false);
  const on = toggledValues(two, true, {});
  assert.equal(on.end2, '"blind"');
  assert.equal(groupOn(two, valueOf(on)), true);
  assert.ok(shown(on).includes('distance2') && shown(on).includes('end2'));
  assert.deepEqual(toggledValues(two, false, { ...on, distance2: '5 mm' }), { end2: '', distance2: '', at2: '', vertex2: '', toPlane2: '', offset2: '' });
  assert.equal(groupOn(draft, valueOf({})), false);
  assert.equal(groupOn(draft, valueOf({}), new Set(['draft'])), true);               // ticked by hand, the angle still 0
  assert.equal(groupOn(draft, valueOf({ draft: '3 deg' })), true);                    // an angle typed (an edit of a drafted extrude)
  assert.ok(!shown({}, new Set(['draft'])).includes('draft2'));                        // a second angle only with Direction 2
  assert.ok(shown({ end2: '"blind"' }, new Set(['draft'])).includes('draft2'));
  assert.deepEqual(toggledValues(thin, true, {}), { thin: 'true' });
  assert.deepEqual(shown({ thin: 'true' }).slice(-2), ['wall', 'wallSide']);
  assert.ok(shown({ thin: 'true', wallSide: '"both"' }).includes('wall2'));
});

test('the panel lays the rows out: loose rows first, then each group in order', () => {
  const rows = params.filter(row => row.name !== 'alongAt' && rowShown(EXTRUDE, row.name, valueOf({}))).map(row => ({ name: row.name }));
  const laid = layoutRows(EXTRUDE, rows);
  assert.deepEqual(laid.map(part => part.group?.id ?? null), [null, 'from', 'direction1', 'direction2', 'draft', 'thin', 'contours']);
  assert.deepEqual(laid[0].rows.map(row => row.name), ['profile', 'plane', 'operation', 'targets', 'reverse']);
  assert.deepEqual(laid[2].rows.map(row => row.name), ['end', 'distance']);
});

const catalog = [EXTRUDE, 'Geometry.Solids.ExtrudeClosedProfile', 'Geometry.Solids.ExtrudeToFace', 'Geometry.Operations.ExtrudeCut', 'Geometry.Operations.ExtrudeCutThroughAll', 'Geometry.Operations.CutToFace']
  .map(cls => ({ class: cls, inputs: cls === EXTRUDE ? params : [], outputs: [] }));
const commands = () => buildRibbon(catalog).flatMap(tab => tab.panels.flatMap(panel => panel.commands));

test('the ribbon Extrude and Cut insert the one Extrude; the older classes stay in their split-button menus', () => {
  const all = commands();
  const extrude = all.find(command => command.label === 'Extrude'), cut = all.find(command => command.label === 'Cut' && command.group === 'Cut');
  assert.equal(extrude.class, EXTRUDE);
  assert.equal(extrude.key, 'e');
  assert.equal(cut.class, EXTRUDE);
  assert.deepEqual(cut.bindings, { operation: '"cut"' });                             // Audit PF-004: one Cut with the end conditions
  assert.equal(cut.key, 'd');
  const extrudes = all.filter(command => command.group === 'Extrude').map(command => command.class);
  const cuts = all.filter(command => command.group === 'Cut').map(command => command.class);
  assert.equal(extrudes[0], EXTRUDE);
  assert.equal(cuts[0], EXTRUDE);
  for (const old of ['Geometry.Solids.ExtrudeClosedProfile', 'Geometry.Solids.ExtrudeToFace']) assert.ok(extrudes.includes(old), old);
  for (const old of ['Geometry.Operations.ExtrudeCut', 'Geometry.Operations.ExtrudeCutThroughAll', 'Geometry.Operations.CutToFace']) assert.ok(cuts.includes(old), old);
  assert.equal(all.filter(command => command.key === 'e' || command.key === 'd').length, 2);   // the shortcut keys moved, not doubled
});

test('a Cut on a model with one body cuts that body, and says it was guessed', () => {
  const entry = catalog[0];
  const suggestions = [{ type: 'Solid', text: 'block.solid' }, { type: 'ClosedProfile', text: 'sketch1.profile' }];
  const made = insertBindings(entry, suggestions, null, [], { operation: '"cut"' }, {});
  assert.equal(made.operation, '"cut"');
  assert.equal(made.targets, '[block.solid]');
  assert.equal(guessedBindings(entry, suggestions, null, [], { operation: '"cut"' }).targets, '[block.solid]');
  const two = insertBindings(entry, [...suggestions, { type: 'Solid', text: 'other.solid' }], null, [], { operation: '"cut"' }, {});
  assert.equal(two.targets, undefined);                                               // two bodies: the person picks
});

test('the faces and vertices each direction goes up to are picked as faces and vertices; the arrow follows Reverse', () => {
  assert.equal(pickOnlyFor(EXTRUDE, 'at'), 'face');
  assert.equal(pickOnlyFor(EXTRUDE, 'at2'), 'face');
  assert.equal(pickOnlyFor(EXTRUDE, 'vertex'), 'vertex');
  assert.equal(pickOnlyFor(EXTRUDE, 'vertex2'), 'vertex');
  assert.deepEqual(directionHintFor(EXTRUDE), { plane: 'plane', length: 'distance', signed: true, reverse: 'reverse', end: 'end', length2: 'distance2', end2: 'end2' });   // end, length2, end2: the second arrow (PF-032)
});

test('the panel, the ribbon and the context menus are wired to it', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /rowShown\(module\.class, row\.name, valueOf, tickedGroups\)/);
  assert.match(form, /layoutRows\(module\.class, shownSteps\)/);
  assert.match(form, /className=\{`step-group/);
  assert.match(form, /hint\?\.reverse && isReversed\(values\[hint\.reverse\]\)/);
  const ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  assert.match(ribbon, /openInsert\(command\.entry, command\.bindings \|\| \{\}\)/);
  const menus = readFileSync(new URL('./src/sceneContext.js', import.meta.url), 'utf8');
  assert.equal((menus.match(/class: 'Geometry\.Solids\.Extrude'/g) || []).length, 2);
  assert.doesNotMatch(menus, /ExtrudeClosedProfile/);
});

// Audit PF-020, PF-041, PF-042, PF-043 (2026-12-08): the rows of the new Extrude options show when their choice uses them
test('offset on up to next and up to body, offset-from-surface options, from vertex or surface, direction of extrusion', () => {
  assert.ok(shown({ end: '"up to next"' }).includes('offset'));
  assert.ok(shown({ end: '"up to body"' }).includes('offset'));
  assert.ok(!shown({ end: '"up to face"' }).includes('offsetMode'));
  assert.deepEqual(shown({ end: '"offset from surface"' }).filter(name => ['offsetMode', 'flipOffset'].includes(name)), ['offsetMode', 'flipOffset']);
  assert.ok(shown({ end2: '"offset from surface"' }).includes('offsetMode'));
  assert.deepEqual(shown({ from: '"vertex"' }).filter(name => name.startsWith('from')), ['from', 'fromVertex']);
  assert.deepEqual(shown({ from: '"surface"' }).filter(name => name.startsWith('from')), ['from', 'fromAt', 'fromSolid']);
  assert.ok(shownAll({}).includes('alongAt'));                                             // Direction of extrusion: always offered
  assert.ok(!shownAll({}).includes('alongSolid') && !shownAll({}).includes('alongAxis'));  // its body and line only once given
  assert.ok(shownAll({ alongSolid: 'block.solid' }).includes('alongSolid'));
  assert.ok(shownAll({ alongAxis: 'sketch.line' }).includes('alongAxis'));
  assert.equal(groupOfRowName('alongAt'), 'direction1');
});

