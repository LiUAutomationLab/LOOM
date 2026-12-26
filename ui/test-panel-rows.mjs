// Hand-built assembly (2026-12-13): what a feature panel opens on, where Enter goes, which rows show, and their words.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { enterStopsAt, firstRow, handleSaysNothing, mateBodyRow, rowChoices, rowNotUsed, splitPrompt, stillNeeded, toolRowName } from './src/panelRows.js';
import { guideStep } from './src/featureGuide.js';
import { readSource } from './testSource.mjs';

const form = readSource(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
const css = ['styles.css', 'featureGuide.css'].map(name => readSource(new URL(`./src/${name}`, import.meta.url), 'utf8')).join('\n');

test('GAP-018, GAP-019, GAP-038, GAP-043: values and hints show whole, and picking does not move the rows', () => {
  assert.match(css, /\.step-head select \{ field-sizing: content; width: auto;/);
  assert.match(css, /\.mf-choice-box input:not\(\[type="checkbox"\]\) \{ max-width: none; \}/);
  assert.match(css, /\.step-row\.kind \.step-head select \{ width: auto !important;/);
  assert.match(css, /\.guide-taken \{[^}]*height: 20px; overflow: hidden;/);
  assert.match(css, /\.browser-muted:not\(\.browser-origin-row\) > span \{ white-space: normal;/);
});

test('GAP-045, GAP-054: an assembly has its own words for no features, and the status bar and the list both say problems', () => {
  const read = name => readSource(new URL(`./src/${name}`, import.meta.url), 'utf8');
  assert.match(read('BrowserTree.jsx'), /assembly \? 'None' : 'Only points and planes so far'/);
  assert.match(read('StatusBar.jsx'), /problems: (?:\$\{problems\.errors\}|\{errors\}) to fix/);
  assert.match(read('ProblemsPanel.jsx'), /\} to fix<\/button>/);
  assert.doesNotMatch(read('ProblemsPanel.jsx'), />[^<{]*\b(issues|warnings)\b/);
});
const CYLINDER = 'Geometry.Solids.Cylinder', HOLES = 'Geometry.Operations.HoleAtPoints', MATE = 'Geometry.Assembly.MateSolid', CONSTRAIN = 'Geometry.Joints.Constrain';
const at = { name: 'axisAt', type: 'List<Point>', default: '[]' }, radius = { name: 'radius', type: 'Length', default: '0.08 m' }, height = { name: 'height', type: 'Length', default: '0 m' };

test('GAP-015, GAP-031: a body with typed sizes opens on its first size, a tool that needs a click on the click', () => {
  assert.equal(firstRow(CYLINDER, [at, radius, height], { radius: '10 mm' }, { inserting: true }).name, 'radius');
  const extrude = [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'alongAt', type: 'List<Point>' }, { name: 'distance', type: 'Length', default: '10 mm' }];
  assert.equal(firstRow('Geometry.Solids.Extrude', extrude, { profile: 's.profile' }, { inserting: true }).name, 'distance');
  assert.equal(firstRow('Geometry.Solids.Extrude', extrude, {}, { inserting: true }).name, 'profile');
  assert.equal(firstRow('Geometry.Hardware.IsoNut', [at, radius], {}, { inserting: true }).name, 'axisAt');
  assert.equal(firstRow('Geometry.Solids.Box', [{ name: 'corner', type: 'Point', required: true }, radius], { corner: 'Origin.O' }, { inserting: true }).name, 'corner');
  assert.equal(firstRow('Geometry.Solids.RevolveProfile', [at, { name: 'angle', type: 'Angle' }], {}, { inserting: true, oneOf: 'axisAt' }).name, 'axisAt', 'a click it cannot do without');
  assert.match(form, /firstRow\(module\.class, steps, values, \{ inserting, oneOf: /);
});

test('GAP-030, GAP-039: Enter stops at every size that shapes the feature, in the cylinder as in the hole', () => {
  assert.ok(enterStopsAt(CYLINDER, height, {}));
  assert.ok(!enterStopsAt(CYLINDER, height, { axisAt: '[Pick(0, 0, 0)]' }), 'the height follows the clicked face');
  assert.ok(!enterStopsAt(CYLINDER, { name: 'diameter', type: 'Length', default: '0 m' }, {}));
  assert.ok(enterStopsAt(HOLES, { name: 'depth', type: 'Length', default: '0 m' }, {}));
  assert.ok(!enterStopsAt('Geometry.Solids.Extrude', { name: 'offset', type: 'Length', default: '0 mm' }, {}));
  assert.match(form, /enterStopsAt\(module\.class, row, values\)/);
});

test('GAP-025, GAP-057: rows the feature does not read are left out', () => {
  const revolve = ['operation', 'targets', 'axisAt', 'axisSolid', 'upTo', 'upToFaceAt', 'upToSolid'].map(name => ({ name }));
  const shown = values => revolve.filter(row => !rowNotUsed('Geometry.Solids.RevolveProfile', row.name, values, revolve)).map(row => row.name);
  assert.deepEqual(shown({}), ['operation', 'axisAt', 'upTo', 'upToFaceAt']);
  assert.deepEqual(shown({ operation: '"join"', axisAt: '[Pick(0, 0, 0)]', upTo: '[Pick(1, 0, 0)]' }), revolve.map(row => row.name));
  assert.ok(!rowNotUsed('Geometry.Solids.RevolveProfile', 'targets', { targets: '[a.solid]' }, revolve), 'a value the file states shows');
  for (const name of ['fromSolid', 'fromFrame', 'toFrame']) assert.ok(rowNotUsed(MATE, name, {}), name);
  assert.ok(mateBodyRow(MATE, 'solid') && mateBodyRow(CONSTRAIN, 'parent') && !mateBodyRow(CYLINDER, 'solid'));
});

test('GAP-035, GAP-058: what is still needed names the clicks, quietly', () => {
  const words = { fromPoint: 'Face on the part', toPoint: 'Face on the other part', solid: 'Part' };
  assert.equal(stillNeeded(MATE, ['solid', 'fromPoint', 'toPoint'], name => words[name]), 'Face on the part, Face on the other part');
  assert.equal(stillNeeded(MATE, ['solid'], name => words[name]), 'Part');
  assert.match(form, /<p className="module-needs" role="status">/);
  assert.doesNotMatch(form, /three-group-error" role="status">\{needsEdges/);
});

test('GAP-020: the first sentence stays, the rest waits behind the icon', () => {
  assert.deepEqual(splitPrompt('Click a face. A rim works too. 2.5 mm is fine.'), ['Click a face.', 'A rim works too. 2.5 mm is fine.']);
  assert.deepEqual(splitPrompt('Blind depth of 2.5 mm'), ['Blind depth of 2.5 mm', '']);
});

test('GAP-016: the guide line uses the row\'s own name', () => {
  const steps = [{ name: 'alongAt', type: 'List<Point>' }];
  assert.equal(guideStep(steps, 'alongAt', () => 'edge', () => 'Direction of extrusion').text, '1 of 1: Direction of extrusion');
  assert.match(form, /guideStep\(drawnSteps, active, picksOf, labelOf\)/);
});

test('GAP-036: the tool and the hole type have their own names', async () => {
  const { toolLabelFor } = await import('./src/toolPrompts.js');
  assert.equal(toolRowName([{ label: 'Hole wizard' }], [{ name: 'kind' }]), 'Tool');
  assert.equal(toolLabelFor('Geometry.Hardware.HoleWizard', 'kind'), 'Hole type');
  assert.equal(toolRowName([{ label: 'Extrude: blind' }], [{ name: 'distance' }]), 'Type');
  assert.equal(toolRowName([{ label: 'Mate', tab: 'Standard' }], [{ name: 'kind' }]), 'Type of mate');
});

test('GAP-037: no depth handle at a hole that goes through', () => {
  assert.ok(handleSaysNothing('Geometry.Hardware.HoleWizard', { field: 'depth' }, '0 m'));
  assert.ok(!handleSaysNothing('Geometry.Hardware.HoleWizard', { field: 'depth' }, '12 mm'));
  assert.ok(!handleSaysNothing('Geometry.Solids.Cylinder', { field: 'height' }, '0 mm'));
});

test('GAP-078: a mate\'s choices in plain words, the MT words unchanged', () => {
  const choices = rowChoices(MATE, { name: 'relation', type: 'String', domain: { options: ['coincident', 'pointOnLine'] } });
  assert.deepEqual(choices, [{ value: '"coincident"', label: 'against each other' }, { value: '"pointOnLine"', label: 'point on the axis' }]);
  assert.equal(rowChoices(CYLINDER, { name: 'operation', type: 'String', domain: { options: ['new'] } })[0].label, 'new');
});

test('GAP-078: the types of mate are the ones a CAD program lists, with a picture', async () => {
  const { currentKind, kindsIn, mateTypes } = await import('./src/mateKindTabs.js');
  const kinds = [{ class: MATE, label: 'Mate: face, hole or edge', tab: 'Standard' }, { class: CONSTRAIN, label: 'Constrain: one relation', tab: 'Standard', bindings: null },
    { class: CONSTRAIN, label: 'Symmetric: mirror about a plane', tab: 'Advanced', bindings: { kind: '"symmetric"' } }];
  const types = mateTypes(kinds);
  assert.deepEqual(kindsIn(types, 'Standard').map(kind => kind.name), ['Mate', 'Coincident', 'Concentric', 'Distance', 'Angle', 'Parallel', 'Perpendicular', 'Tangent']);
  assert.equal(currentKind(types, CONSTRAIN, {}).name, 'Coincident');
  assert.equal(currentKind(types, CONSTRAIN, { kind: '"distance"' }).name, 'Distance');
  const tabs = readSource(new URL('./src/MateKindTabs.jsx', import.meta.url), 'utf8');
  for (const kind of types) assert.match(tabs, new RegExp(`\\n  ${kind.picture}: <`), `${kind.name} has a picture`);
});

test('GAP-078: changing the type of mate keeps the two clicks and how the faces sit', async () => {
  const { carryKindValues } = await import('./src/moduleCommands.js');
  const clicks = { fromPoint: 'Pick(0, 0, 0, 0, 0, 1)', toPoint: 'Pick(1, 0, 0, 0, 0, 1)' }, inputs = ['fromPoint', 'toPoint', 'flip'].map(name => ({ name }));
  assert.deepEqual(carryKindValues({ ...clicks, flip: 'true' }, MATE, CONSTRAIN, inputs), clicks, 'against each other on both');
  assert.equal(carryKindValues(clicks, CONSTRAIN, MATE, inputs).flip, 'true');
  assert.equal(carryKindValues({ ...clicks, flip: 'true' }, MATE, 'Geometry.Joints.RigidJoint', inputs).flip, 'true');
  const faceMate = [{ name: 'kind', domain: { options: ['mate', 'align'] } }];
  assert.deepEqual(carryKindValues({ kind: '"distance"' }, CONSTRAIN, 'Geometry.Joints.MateFaces', faceMate), {}, 'a word the new type does not know');
});

test('GAP-077: a row names the part behind a mate, not the mate', async () => {
  const { bodyWords } = await import('./src/panelRows.js');
  const { suggestionsFor } = await import('./src/moduleCommands.js');
  const solid = [{ name: 'solid', type: 'Solid' }];
  const modules = [{ name: 'flanged_bush_1', class: 'User.Bush', outputs: solid }, { name: 'mate_solid_1', class: MATE, outputs: solid, bindings: { solid: 'flanged_bush_1.solid' } },
    { name: 'constrain_1', class: CONSTRAIN, outputs: solid, bindings: { solid: 'mate_solid_1.solid' } }, { name: 'split_1', class: 'Geometry.Operations.Split', outputs: [{ name: 'above', type: 'Solid' }, { name: 'below', type: 'Solid' }] }];
  const items = suggestionsFor(modules);
  assert.equal(bodyWords('constrain_1.solid', items), 'Flanged bush 1');
  assert.equal(bodyWords('[mate_solid_1.solid, flanged_bush_1.solid]', items), 'Flanged bush 1, Flanged bush 1');
  assert.equal(bodyWords('split_1.above', items), 'Split 1 · above');
  assert.equal(bodyWords('12 mm', items), null);
});
