import assert from 'node:assert/strict';
import test from 'node:test';
import { referenceFor, defaultTarget, guideStep, takenSelections, toggleReference, firstMissingSelection, statusPrompt, endControls, hasEndControls, isMerged, mergeValue, reverseValue, snapAxisDistance, axisFaceStops } from './src/featureGuide.js';

const steps = [{ name: 'profile', type: 'Profile', required: true }, { name: 'plane', type: 'Plane', required: true }, { name: 'distance', type: 'Length' }];
const none = () => null;

test('the guide line counts the open step and says select or set', () => {
  assert.equal(guideStep(steps, 'profile', none).text, '1 of 3: Select profile');
  assert.equal(guideStep(steps, 'distance', none).text, '3 of 3: Set distance');
  assert.equal(guideStep(steps, 'nothing', none), null);
  assert.equal(guideStep([{ name: 'at', type: 'List<Point>' }], 'at', () => 'edge').text, '1 of 1: Select edges');
  assert.equal(guideStep([{ name: 'edgeLength', type: 'Length' }], 'edgeLength', none).text, '1 of 1: Set edge length');
});

test('what the selections took is listed, without raw picks', () => {
  assert.deepEqual(takenSelections(steps, { profile: 'sketch1.profile', plane: '', distance: '5 mm' }, none), [{ name: 'profile', text: 'sketch1.profile' }]);
  assert.deepEqual(takenSelections([{ name: 'at', type: 'List<Point>' }], { at: '[Pick(0, 0, 1), Pick(1, 0, 1)]' }, () => 'face'), [{ name: 'at', text: '[pick, pick]' }]);
});

test('clicking what is already selected removes it', () => {
  assert.deepEqual(toggleReference('a.profile', 'Profile', 'a.profile'), { value: '', removed: true });
  assert.deepEqual(toggleReference('b.profile', 'Profile', 'a.profile'), { value: 'b.profile', removed: false });
  assert.deepEqual(toggleReference('b.solid', 'List<Solid>', '[a.solid, b.solid]'), { value: '[a.solid]', removed: true });
  assert.deepEqual(toggleReference('a.solid', 'List<Solid>', '[a.solid]'), { value: '', removed: true });
  assert.deepEqual(toggleReference('c.solid', 'List<Solid>', '[a.solid]'), { value: '[a.solid, c.solid]', removed: false });
  assert.deepEqual(toggleReference('c.solid', 'List<Solid>', ''), { value: '[c.solid]', removed: false });
  assert.deepEqual(toggleReference(null, 'Solid', 'x'), { value: 'x', removed: false });
});

test('right-clicking before a required selection says what to select first', () => {
  assert.equal(firstMissingSelection(steps, {}, none).text, 'Select profile first');
  assert.equal(firstMissingSelection(steps, { profile: 'a.profile' }, none).text, 'Select plane first');
  assert.equal(firstMissingSelection(steps, { profile: 'a.profile', plane: 'a.plane' }, none), null);
});

test('status prompts are short and name what to pick', () => {
  assert.equal(statusPrompt({ name: 'plane', type: 'Plane' }), 'Select a face or a plane');
  assert.equal(statusPrompt({ name: 'at', type: 'List<Point>' }, 'edge', 'Fillet'), 'Fillet: Select edges in the 3D view');
  assert.equal(statusPrompt({ name: 'depth', type: 'Length' }), 'Type a depth or drag the handle');
  assert.equal(statusPrompt(null), '');
});

test('end controls are read from the class inputs', () => {
  const extrude = [{ name: 'flip', type: 'Boolean' }, { name: 'operation', type: 'String', domain: { options: ['new', 'join', 'cut', 'intersect'] } }, { name: 'startOffset', type: 'Length' }];
  assert.deepEqual(endControls(extrude), { reverse: 'flip', merge: 'operation', direction: null, from: 'startOffset' });
  assert.deepEqual(endControls([{ name: 'direction', type: 'String', domain: { options: ['forward', 'backward', 'both'] } }]).direction, 'direction');
  assert.equal(hasEndControls(endControls([{ name: 'distance', type: 'Length' }])), false);
  assert.equal(isMerged('"join"'), true); assert.equal(isMerged('"new"'), false);
  assert.equal(mergeValue(true, '"new"'), '"join"'); assert.equal(mergeValue(false, '"join"'), '"new"'); assert.equal(mergeValue(false, '"cut"'), '"cut"');
  assert.equal(reverseValue('false'), 'true'); assert.equal(reverseValue(''), 'true'); assert.equal(reverseValue('true'), 'false');
});

test('the extrude arrow sticks to a face of the model box; Alt frees it', () => {
  const box = { low: [0, 0, 0], high: [0.1, 0.1, 0.05] };
  assert.equal(snapAxisDistance([0.05, 0.05, 0], [0, 0, 1], 0.048, box, 0.004), 0.05);
  assert.equal(snapAxisDistance([0.05, 0.05, 0], [0, 0, 1], 0.048, box, 0.004, true), 0.048);
  assert.equal(snapAxisDistance([0.05, 0.05, 0], [0, 0, 1], 0.03, box, 0.004), 0.03);
  assert.equal(snapAxisDistance([0.05, 0.05, 0], [0, 0, 1], 0.03, null, 0.004), 0.03);
});

test('a click means the module output of the field type; a merge joins the newest free solid', () => {
  const list = [{ text: 'a.solid', type: 'Solid', consumed: true }, { text: 'a.plane', type: 'Plane' }, { text: 'b.solid', type: 'Solid' }, { text: 'c.solid', type: 'Solid', consumed: true }];
  assert.equal(referenceFor('a', 'Plane', list), 'a.plane');
  assert.equal(referenceFor('a', 'List<Solid>', list), 'a.solid');
  assert.equal(referenceFor('z', 'Plane', list), null);
  assert.equal(defaultTarget(list), 'b.solid');
  assert.equal(defaultTarget([]), null);
});

import { valueHandleFor } from './src/moduleCommands.js';
test('a class with two sizes shows the handle of the field being edited; a hole depth runs against the face normal', () => {
  assert.equal(valueHandleFor('Geometry.Operations.CircularPattern').field, 'count');
  assert.equal(valueHandleFor('Geometry.Operations.CircularPattern', 'angle').unit, 'deg');
  assert.equal(valueHandleFor('Geometry.Operations.LinearPattern', 'count').unit, 'count');
  assert.equal(valueHandleFor('Geometry.Operations.LinearPattern', 'dx').along, 'fixed');
  assert.deepEqual([valueHandleFor('Geometry.Operations.HoleAtPoints').field, valueHandleFor('Geometry.Operations.HoleAtPoints').invert], ['depth', true]);
  assert.equal(valueHandleFor('Geometry.Solids.Box'), null);
});
test('a sweep has handles for its start twist, its turn over the path and its end scale; the end scale is a ratio', () => {
  const sweep = 'Geometry.Solids.Sweep';
  assert.equal(valueHandleFor(sweep).field, 'twist');
  assert.deepEqual([valueHandleFor(sweep, 'endTwist').unit, valueHandleFor(sweep, 'endTwist').max], ['deg', 3600]);
  const scale = valueHandleFor(sweep, 'endScale');
  assert.deepEqual([scale.unit, scale.min, scale.max], ['scale', 0.01, 100]);
});

import { wizardStepsFor, wizardPrompt } from './src/featureGuide.js';
test('the hole wizard keeps to its steps and explains the typed diameter', () => {
  assert.deepEqual(wizardStepsFor('Geometry.Hardware.HoleWizard'), ['solid', 'at', 'positions', 'kind', 'size', 'diameter', 'depth']);   // positions: Audit PF-006 (2026-12-08)
  assert.equal(wizardStepsFor('Geometry.Solids.Box'), null);
  assert.match(wizardPrompt('diameter', { size: '"M8"' }), /Type another diameter to use it/);
  assert.match(wizardPrompt('diameter', { diameter: '7 mm', size: '"M8"' }), /7 mm is used instead of M8/);
  assert.match(wizardPrompt('size', { diameter: '0 mm' }), /standard size M6 sets the diameter/);
  assert.match(wizardPrompt('depth', {}), /^Goes through/);
  assert.match(wizardPrompt('depth', { depth: '8 mm' }), /0 goes through/);
});

test('a click on a sketch fills a list of profiles with its closed profile (Loft, sketch pass 5)', async () => {
  const { referenceFor } = await import('./src/featureGuide.js');
  const suggestions = [{ text: 'sketch1.plane', type: 'Plane' }, { text: 'sketch1.profile', type: 'ClosedProfile' }, { text: 'sketch1.path', type: 'Curve' }];
  assert.equal(referenceFor('sketch1', 'List<Profile>', suggestions), 'sketch1.profile');
  assert.equal(referenceFor('sketch1', 'ClosedProfile', suggestions), 'sketch1.profile');
  assert.equal(referenceFor('sketch1', 'Curve', suggestions), 'sketch1.path', 'the exact type before a kind of it');
  assert.equal(referenceFor('sketch1', 'Solid', suggestions), null);
});

// Audit PF-005 (2026-12-08): the panel's rows read 'sketch_1.profile', 'sketch_1.plane' and 'From plane default []'. They are said in words; the values stay.
test('panel rows say references in words, an empty plane list as the sketch plane, and leave out a plane that comes with the sketch', async () => {
  const { valueWords, defaultWords, planeRowsWithSketch, moduleWords } = await import('./src/featureGuide.js');
  assert.equal(valueWords('sketch_1.profile'), 'Sketch 1 · profile');
  assert.equal(valueWords('topWood.solid'), 'Top wood · solid');
  assert.equal(valueWords('[a.solid, sketch_2.plane]'), 'A · solid, Sketch 2 · plane');
  assert.equal(valueWords('Origin.XY'), 'XY plane');
  assert.equal(valueWords('inputs.wall'), 'inputs.wall');           // a parameter and an expression are shown as typed
  assert.equal(valueWords('10 mm + 2 mm'), '10 mm + 2 mm');
  assert.equal(valueWords('[]'), 'none');
  assert.equal(moduleWords('Sketch1'), 'Sketch 1');
  assert.equal(defaultWords({ name: 'fromPlane', type: 'List<Plane>', default: '[]' }), '(sketch plane)');
  assert.equal(defaultWords({ name: 'targets', type: 'List<Solid>', default: '[]' }), 'none');
  assert.equal(defaultWords({ name: 'operation', type: 'String', default: '"new"' }), 'default new');
  assert.equal(defaultWords({ name: 'distance', type: 'Length', default: '1 m' }, text => text.replace('1 m', '1000 mm')), 'default 1000 mm');
  assert.equal(defaultWords({ name: 'x', type: 'Real' }), '');
  const rows = [{ name: 'profile', type: 'ClosedProfile' }, { name: 'plane', type: 'Plane' }, { name: 'distance', type: 'Length' }];
  assert.deepEqual(planeRowsWithSketch(rows, { profile: 'sketch_1.profile', plane: 'sketch_1.plane' }), ['plane']);
  assert.deepEqual(planeRowsWithSketch(rows, { profile: 'sketch_1.profile', plane: 'Origin.XY' }), []);        // chosen by hand: its row stays
  assert.deepEqual(planeRowsWithSketch(rows, { profile: 'sketch_2.profile', plane: 'sketch_1.plane' }), []);   // another sketch's plane: shown, so it can be seen
  const { readFileSync } = await import('node:fs');
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const text = bodyWords\(values\[row\.name\], suggestions\) \|\| valueWords\(values\[row\.name\]\);/);
  assert.match(form, /isPrimary = row => \(withSketch\.includes\(row\.name\)[^)]*\)[^?]*&& active !== row\.name \? false/);   // with the rows a click fills (TG re-check batch C)
});
