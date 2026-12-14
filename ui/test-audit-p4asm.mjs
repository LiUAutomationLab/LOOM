// Design-tools audit, "partly fixed" assembly rows finished (2026-12-09): AS-009, AS-014, AS-015, AS-022, TG-107, TG-109, TG-014.
// The server side is in tests/test_audit_p4asm_*.py and tests/test_audit_r3_as009_mates.py.
// Run: node --test test-audit-p4asm.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { missingRequired, pickOnlyFor, pickLabelFor } from './src/moduleCommands.js';
import { toolPromptFor, toolLabelFor } from './src/toolPrompts.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

// AS-009: the Path mate's path is a click on an edge of the other part (and its smooth run), not curves made first
test('AS-009: a click on an edge fills the Path mate path', () => {
  assert.equal(pickOnlyFor('Geometry.Joints.PathMate', 'pathAt'), 'edge');
  assert.equal(pickLabelFor('Geometry.Joints.PathMate', 'pathAt'), 'Path edges');
  assert.match(source('ModuleForm.jsx'), /PathMate: \{ fromPoint: 'solid', pathAt: 'pathSolid' \}/, 'the edge click fills the path body, the part click the part');
  const describe = { parameters: [{ name: 'solid', type: 'Solid', required: true }, { name: 'fromPoint', type: 'Point', required: true },
    { name: 'path', type: 'List<Curve>' }, { name: 'pathSolid', type: 'Solid' }, { name: 'pathAt', type: 'List<Point>', default: '[]' }] };
  assert.deepEqual(missingRequired(describe, { solid: 'a.solid', fromPoint: 'p.point' }), ['path'], 'a path or a clicked edge is needed');
  assert.deepEqual(missingRequired(describe, { solid: 'a.solid', fromPoint: 'p.point', pathSolid: 'b.solid', pathAt: '[Pick(0, 0, 0, 1, 0, 0)]' }), []);
  assert.match(toolPromptFor('Geometry.Joints.PathMate', 'pathAt'), /run on smoothly/);
  assert.equal(toolLabelFor('Geometry.Joints.PathMate', 'tangentChain'), 'Take the smooth run of edges');
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/14Joints/PathMate.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter List<Curve> path optional;/);
  assert.match(mt, /parameter List<Point> pathAt default \[\];/);
  assert.match(mt, /parameter Boolean tangentChain default true;/);
});

// AS-015: a circular component pattern round any axis clicked, and a row along an edge clicked
test('AS-015: "edge" in the pattern answer makes the axis or the way a click', async () => {
  const { patternStep, clickedPatternParams } = await import('./src/componentPattern.js');
  assert.deepEqual(patternStep('6 round edge'), { count: 6, kind: 'circular', angle: 0, click: 'axis' });
  assert.deepEqual(patternStep('4, 90 deg, edge'), { count: 4, kind: 'circular', angle: 90, click: 'axis' });
  assert.deepEqual(patternStep('3, 50, edge'), { count: 3, spacing: 50, click: 'along' });
  assert.equal(patternStep('3, edge'), null);
  assert.deepEqual(patternStep('3, 50, 0, 0'), { count: 3, dx: 50, dy: 0, dz: 0 }, 'the typed row is unchanged');
  const axis = clickedPatternParams(patternStep('4, 90 deg, edge'), { kind: 'edge', point: [0.07, 0.03, 0.01], direction: [0, 0, 1] }, 'post');
  assert.deepEqual(axis, { count: 4, kind: 'circular', angle: 90, axisAt: 'Pick(0.07, 0.03, 0.01, 0, 0, 1)', axisBody: 'post' });
  assert.equal(clickedPatternParams(patternStep('6 round edge'), { kind: 'face', point: [0, 0, 0] }, ''), null, 'no body clicked');
  assert.deepEqual(clickedPatternParams(patternStep('3, 50, edge'), { kind: 'edge', point: [0, 0, 0], direction: [1, 0, 0] }, 'x'), { count: 3, spacing: 50, along: [1, 0, 0] });
  assert.equal(clickedPatternParams(patternStep('3, 50, edge'), { kind: 'face', point: [0, 0, 0], direction: [0, 0, 1] }, 'x'), null, 'a face is not a way');
  assert.match(source('BrowserTree.jsx'), /pickOnce\(detail => \{\r?\n\s+const body = detail\.objectId/);
});

// AS-022: the explode panel lists the steps (select, reorder, how far, how much it turns, delete); the triad's ring writes a turn in the step
test('AS-022: the explode step list orders, renumbers and reads its values', async () => {
  const { explodeStepRows, reorderedSteps, amountText } = await import('./src/p6/explodePlay.js');
  const rows = [
    { name: 'lid_explode', class: 'Geometry.Assembly.ExplodeSolid', bindings: { step: '2', direction: '"vector"', distance: '30 mm', turn: '90 deg' } },
    { name: 'pin_explode', class: 'Geometry.Assembly.ExplodeSolid', bindings: { step: '1', direction: '"vector"', distance: '10 mm' } },
    { name: 'all_explode', class: 'Geometry.Assembly.ExplodeSolids', bindings: { factor: '0.8' } },
  ];
  const list = explodeStepRows(rows);
  assert.deepEqual(list.map(row => [row.name, row.step, row.how, row.amount, row.turn, row.turns]), [
    ['pin_explode', 1, 'distance', '10 mm', '0 deg', true], ['lid_explode', 2, 'distance', '30 mm', '90 deg', true], ['all_explode', 0, 'factor', '0.8', '0 deg', false]]);
  assert.deepEqual(reorderedSteps(rows, 'lid_explode', -1), { lid_explode: { step: '1' }, pin_explode: { step: '2' } });
  assert.deepEqual(reorderedSteps(rows, 'lid_explode', 1), { lid_explode: { step: '3' }, all_explode: { step: '2' } }, 'an always-moved row gets its place');
  assert.deepEqual(reorderedSteps(rows, 'pin_explode', -1), {}, 'already first');
  assert.equal(amountText('25', 'distance'), '25 mm');
  assert.equal(amountText('45', 'turn'), '45 deg');
  assert.equal(amountText('1.2 in', 'distance'), '1.2 in');
  assert.equal(amountText('0.7', 'factor'), '0.7');
  assert.equal(amountText('far', 'distance'), null);
  const dialog = source('p6/P6Dialogs.jsx');
  assert.match(dialog, /reorder\(step\.name, -1\)/);
  assert.match(dialog, /commit\(step\.name, 'turn', text\)/);
  assert.match(dialog, /mt-select-feature', \{ detail: \{ name, part: true \} \}/);
});

// TG-107: a contact set is one list of parts; the older first-part row is optional and never guessed
test('TG-107: New contact set asks for the parts only', async () => {
  const { mayGuess } = await import('./src/insertGuesses.js');
  const entry = { class: 'Geometry.Joints.ContactSet', inputs: [{ name: 'solid', type: 'Solid' }, { name: 'solids', type: 'List<Solid>', required: true }] };
  assert.equal(mayGuess(entry, entry.inputs[0]), false, 'the first-part row is not filled from the newest body');
  assert.equal(toolLabelFor('Geometry.Joints.ContactSet', 'solids'), 'Parts');
  assert.match(toolPromptFor('Geometry.Joints.ContactSet', 'solid'), /^Not needed/);
  const describe = { parameters: [{ name: 'solid', type: 'Solid' }, { name: 'solids', type: 'List<Solid>', required: true }] };
  assert.deepEqual(missingRequired(describe, { solids: '[a.solid, b.solid]' }), [], 'the list alone is enough');
  const mt = readFileSync(new URL('../model_library/Standard Library/Geometry/14Joints/ContactSet.mt', import.meta.url), 'utf8');
  assert.match(mt, /parameter Solid solid optional;/);
  assert.match(mt, /parameter List<Solid> solids required;/);
});

// TG-109: Place and Place many turn by a drag round an arc about the hinge, in steps of 5 degrees; the typed angle still works
test('TG-109: the rotate handle of Place many', async () => {
  const { arcCentre, arcDegrees, hingeAxis, hingeFrom, snapDegrees } = await import('./src/arcHandle.js');
  const { valueHandleFor } = await import('./src/moduleCommands.js');
  assert.deepEqual(valueHandleFor('Geometry.Operations.PlaceSolids', 'angle'), { field: 'angle', anchor: 'hinge', unit: 'deg', min: -360, max: 360, activeOnly: true });
  assert.equal(valueHandleFor('Geometry.Operations.PlaceSolids', 'dx'), null, 'the arrow keeps the view while another row is open');
  assert.equal(valueHandleFor('Geometry.Operations.PlaceSolid', 'angle').anchor, 'hinge');
  const trace = [{ instance_path: 'algorithm.other', class: 'Geometry.Operations.PlaceSolid', outputs: { solid: { placeHinge: [[9, 9, 9], [9, 9, 10]] } } },
    { instance_path: 'algorithm.many.copy', class: 'Geometry.Operations.PlaceSolid', outputs: { solid: { placeHinge: [[0.1, 0, 0], [0.1, 0, 0.2]] } } },
    { instance_path: 'algorithm.many', class: 'Geometry.Operations.PlaceSolids', outputs: { placed: [{ placeHinge: [[0.1, 0, 0], [0.1, 0, 0.2]] }] } }];
  assert.deepEqual(hingeFrom(trace, 'many'), [[0.1, 0, 0], [0.1, 0, 0.2]]);
  assert.deepEqual(hingeFrom(trace, 'other'), [[9, 9, 9], [9, 9, 10]]);
  assert.deepEqual(hingeFrom(trace, ''), [[0.1, 0, 0], [0.1, 0, 0.2]], 'inserting: the newest Place row with a hinge');
  assert.equal(hingeFrom(trace, 'nothing'), null);
  assert.deepEqual(arcCentre([[0, 0, 0], [0, 0, 2]], [5, 5, 1]), [0, 0, 1]);
  assert.deepEqual(hingeAxis([[0, 0, 0], [0, 0, 2]]), [0, 0, 1]);
  // a quarter turn the eye sees anticlockwise (screen y down): +90 about an axis toward the viewer, -90 about one away
  assert.equal(Math.round(arcDegrees([100, 100], [150, 100], [100, 50], 1)), 90);
  assert.equal(Math.round(arcDegrees([100, 100], [150, 100], [100, 50], -1)), -90);
  assert.equal(Math.round(arcDegrees([100, 100], [50, 101], [50, 99], 1)), -2, 'across the back, the short way round');
  assert.equal(snapDegrees(43), 45);
  assert.equal(snapDegrees(-2), 0);
  assert.equal(Object.is(snapDegrees(-2), -0), false);
  assert.equal(snapDegrees(43.26, 5, true), 43.3, 'Alt frees it');
  assert.match(toolPromptFor('Geometry.Operations.PlaceSolids', 'angle'), /drag the ring round the arc/);
  assert.match(toolPromptFor('Geometry.Operations.PlaceSolid', 'angle'), /drag the ring round the arc/);
  const view = source('ThreeWireframe.jsx');
  assert.match(view, /handle\.unit === 'deg' && handle\.arc\) \{/);
  assert.match(view, /snapDegrees\(handleDrag\.startValue \+ handleDrag\.turned, ARC_SNAP_DEGREES, event\.altKey\)/);
  assert.match(source('ModuleForm.jsx'), /\.\.\.\(hingeArc\?\.arc \? \{ arc: hingeArc\.arc \} : \{\}\)/);
});

// TG-014: Cable travel from one cable, the joint and its two values; the engine copies the route at both poses
test('TG-014: Cable travel from one cable', async () => {
  const { cableTravelParams, cableTravelStart, guessJoint } = await import('./src/cableTravelAsk.js');
  const modules = [{ name: 'hinge', class: 'Geometry.Joints.RevoluteJoint' }, { name: 'feed', class: 'Geometry.Pipes.PipeRoute' }, { name: 'wire', class: 'Geometry.Cables.CableRun' }];
  assert.equal(guessJoint(modules), 'hinge');
  assert.equal(cableTravelStart(modules), 'hinge, 0, 90');
  assert.equal(cableTravelStart([]), 'joint, 0, 90');
  assert.deepEqual(cableTravelParams('hinge, 0, 90', 'wire'), { cable: 'wire', joint: 'hinge', valueA: '0', valueB: '90' });
  assert.deepEqual(cableTravelParams('slide, 0 mm, 40 mm, 20', 'wire'), { cable: 'wire', joint: 'slide', valueA: '0 mm', valueB: '40 mm', slack: '20' });
  assert.equal(cableTravelParams('hinge, 0', 'wire'), null);
  assert.equal(cableTravelParams('hinge, open, 90', 'wire'), null);
  const tree = source('BrowserTree.jsx');
  assert.match(tree, /action === 'cableTravel'/);
  assert.match(tree, /moduleTools\.run\('cable\.travel', params\)/);
  assert.match(source('commandMap.js'), /action: 'module:cableTravel'/);
});
