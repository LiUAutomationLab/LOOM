// Tool guide audit, batch I (2026-12-09): construction-data tools and inputs that had to be made first (constructionInputs.js).
// Run: node --test test-construction-inputs.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { carriedTo, constructionStep, copiedPick, droppedIndex, fillsOwnBodies, makeFirstFor, mateSetClick, nextPickAfter, oneOfMissing, planeWithSketch,
  sketchBindings, sketchRowFor } from './src/constructionInputs.js';
import { pickLimitFor, pickOnlyFor, pickSnapFor } from './src/moduleCommands.js';
import { bindingsAfterSketch, openAfterMake, openAfterSketch, pendingFor, pendingMake } from './src/sketchThenFeature.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';
import { groupsFor } from './src/panelGroups.js';
import { COMMAND_TABS } from './src/commandMap.js';

const G = 'Geometry.';
const ribbonClasses = tab => COMMAND_TABS.find(item => item.id === tab)?.panels.flatMap(panel => panel.commands.map(command => command.class)) || [];

test('TG-232, TG-253, TG-174/175, TG-233, TG-280, TG-090, TG-060: the rows are clicks on one kind of thing', () => {
  assert.equal(pickOnlyFor(`${G}Operations.RemoveBody`, 'at'), 'face');            // a click anywhere on the body names it
  assert.equal(toolLabelFor(`${G}Operations.RemoveBody`, 'at'), 'Bodies to remove');
  assert.equal(pickOnlyFor(`${G}Surfaces.SurfaceFiller`, 'near'), 'edge');          // the hole's edge
  assert.equal(pickOnlyFor(`${G}Curves.NormalProjectProfile`, 'face'), 'face');
  assert.equal(pickOnlyFor(`${G}Curves.NormalProjectCurve`, 'face'), 'face');
  assert.equal(pickOnlyFor(`${G}Operations.ReplaceFace`, 'targetAt'), 'face');
  assert.equal(pickOnlyFor(`${G}Weldments.TrimExtendMember`, 'faceAt'), 'face');
  assert.equal(pickLimitFor(`${G}Weldments.TrimExtendMember`, 'faceAt'), 1);       // one face; another click moves it
  assert.equal(pickOnlyFor(`${G}Hardware.FastenerInHole`, 'at'), 'face');
  assert.equal(pickOnlyFor(`${G}Solids.BoundaryFill`, 'at'), 'face');
  assert.equal(pickLimitFor(`${G}Operations.RemoveBody`, 'at'), null);              // several bodies
  assert.equal(pickLimitFor(`${G}Operations.ScaleSolid`, 'about'), 1);              // TG-237: one point to scale about
});

test('TG-270: a Series click lands on the middle of the hole; Bolt circle first leads there and back', () => {
  assert.equal(pickOnlyFor(`${G}Hardware.IsoFastenerSeries`, 'at'), 'face');
  assert.equal(pickSnapFor(`${G}Hardware.IsoFastenerSeries`, 'at'), 'centre');
  const lead = makeFirstFor(`${G}Hardware.IsoFastenerSeries`, 'at', '', []);
  assert.equal(lead.class, `${G}Points.BoltCircle`);
  assert.equal(lead.label, 'Bolt circle first');
  assert.equal(makeFirstFor(`${G}Hardware.IsoFastenerSeries`, 'at', 'bc1.points', []), null);      // filled: no lead
});

test('TG-090: the wall click also names the opening, until the opening is set on its own', () => {
  const cls = `${G}Hardware.FastenerInHole`, click = '[Pick(0.01, 0, 0.02, 1, 0, 0)]';
  assert.deepEqual(copiedPick(cls, 'at', click, {}), { opening: 'Pick(0.01, 0, 0.02, 1, 0, 0)' });
  assert.deepEqual(copiedPick(cls, 'at', '[Pick(0.02, 0, 0.02)]', { at: click, opening: 'Pick(0.01, 0, 0.02, 1, 0, 0)' }), { opening: 'Pick(0.02, 0, 0.02)' });   // still the copy: follows
  assert.deepEqual(copiedPick(cls, 'at', '[Pick(0.02, 0, 0.02)]', { at: click, opening: 'Pick(0.01, 0, 0.02, 0, 0, 1)' }), { opening: 'Pick(0.02, 0, 0.02)' });   // the saved copy points out of the hole (TR-068)
  assert.deepEqual(copiedPick(cls, 'at', click, { opening: 'Pick(0, 0, 0.03)' }), {});            // clicked by hand: kept
  assert.deepEqual(copiedPick(`${G}Operations.FilletEdges`, 'at', click, {}), {});
  assert.equal(constructionStep(cls, 'opening'), false);                                            // under More
});

test('TG-105: a Mate set is two face clicks a mate; the clicks fill the parts and their numbers', () => {
  const cls = `${G}Joints.MateSet`;
  assert.equal(pickOnlyFor(cls, 'fromPoints'), 'face');
  assert.equal(fillsOwnBodies(cls), true);
  assert.equal(nextPickAfter(cls, 'fromPoints'), 'toPoints');
  assert.equal(nextPickAfter(cls, 'toPoints'), 'fromPoints');
  let values = { kinds: '[]' };
  const first = mateSetClick(cls, 'fromPoints', values, 'lid.solid');      // the moving part: part 1, a coincident mate
  assert.deepEqual(first, { parts: '[lid.solid]', fromParts: '[1]', kinds: '["coincident"]' });
  values = { ...values, ...first, fromPoints: '[Pick(0, 0, 0.01)]' };
  const second = mateSetClick(cls, 'toPoints', values, 'box.solid');       // no ground yet: the part clicked onto is the ground, part 0
  assert.deepEqual(second, { ground: 'box.solid', toParts: '[0]' });
  values = { ...values, ...second, toPoints: '[Pick(0, 0, 0.01)]' };
  const third = mateSetClick(cls, 'fromPoints', values, 'lid.solid');       // a second mate on the same part: no new part
  assert.deepEqual(third, { fromParts: '[1, 1]', kinds: '["coincident","coincident"]' });
  assert.deepEqual(droppedIndex(cls, 'fromPoints', { fromParts: '[1, 1]' }), { fromParts: '[1]' });
  assert.deepEqual(droppedIndex(cls, 'toPoints', { toParts: '[0]' }, true), { toParts: '' });
  assert.equal(mateSetClick(`${G}Assembly.MateSolid`, 'fromPoint', {}, 'a.solid'), null);
  assert.equal(constructionStep(cls, 'fromParts'), false);
});

test('Sketch it now on a line, path or curve row fills that row with the sketch output of its type', () => {
  assert.equal(sketchRowFor(`${G}SheetMetal.Bead`, 'path'), true);
  assert.deepEqual(sketchBindings(`${G}SheetMetal.Bead`, { name: 'path', type: 'Line' }, 'sketch_2'), { path: 'sketch_2.lines[0]' });                      // TG-183
  assert.deepEqual(sketchBindings(`${G}Weldments.StructuralMember`, { name: 'paths', type: 'List<Line>' }, 'frame'), { paths: 'frame.lines' });           // TG-279
  assert.deepEqual(sketchBindings(`${G}Weldments.BentTube`, { name: 'path', type: 'Curve' }, 's'), { path: 's.path' });                                 // TG-275
  assert.deepEqual(sketchBindings(`${G}Operations.Web`, { name: 'paths', type: 'List<Curve>' }, 's'), { paths: 's.paths', plane: 's.plane' });          // TG-158: its plane too
  assert.deepEqual(planeWithSketch(`${G}Operations.Web`, 'paths', 'sketch_3.paths'), { plane: 'sketch_3.plane' });                                   // a clicked sketch too
  assert.deepEqual(planeWithSketch(`${G}Operations.Web`, 'solid', 'box.solid'), {});
  // the panel comes back with that row filled, and not every profile row (Custom member: the frame's sketch is not its section)
  const custom = { class: `${G}Weldments.CustomStructuralMember`, inputs: [{ name: 'paths', type: 'List<Line>', required: true }, { name: 'section', type: 'ClosedProfile', required: true }] };
  assert.deepEqual(bindingsAfterSketch(custom, { section: 'sec.profile' }, 'frame', 'paths'), { section: 'sec.profile', paths: 'frame.lines' });
  const pending = pendingFor(custom, {}, 'sketch', 1000, 'paths');
  assert.deepEqual(openAfterSketch(pending, { sketch: 'frame', now: 2000 }), { paths: 'frame.lines' });
  // a profile row keeps HS-08's rule
  assert.deepEqual(bindingsAfterSketch(custom, {}, 'sec', 'section'), { section: 'sec.profile' });
  for (const [cls, port] of [['Weldments.CustomStructuralMember', 'paths'], ['Operations.RevolvedRib', 'path'], ['Solids.EvolvedSweep', 'outline'], ['Solids.EvolvedSweep', 'section'],
    ['Operations.PatternOnPath', 'path'], ['Operations.SplitBySurface', 'paths'], ['Surfaces.ExtrudeSurface', 'curve'], ['Surfaces.FillSurface', 'curves'],
    ['SheetMetal.PathFlange', 'path'], ['Solids.GuidedLoft', 'guides'], ['Curves.NormalProjectCurve', 'curve']]) assert.equal(sketchRowFor(`${G}${cls}`, port), true, `${cls}.${port}`);
});

test('TG-098: At origins leads to Joint origin and comes back with the part carrying it', () => {
  const cls = `${G}Joints.OriginJoint`, suggestions = [{ text: 'jo1.solid', type: 'Solid', from: `${G}Joints.JointOrigin` }, { text: 'box.solid', type: 'Solid', from: `${G}Solids.Box` }];
  const lead = makeFirstFor(cls, 'solid', 'box.solid', suggestions);
  assert.equal(lead.label, 'Add joint origin');
  assert.deepEqual(carriedTo(lead, { solid: 'box.solid' }, 'solid'), { solid: 'box.solid' });       // the joint origin goes on the part chosen
  assert.equal(makeFirstFor(cls, 'solid', 'jo1.solid', suggestions), null);                           // already a joint origin's part
  assert.ok(makeFirstFor(cls, 'parent', '', suggestions));
  const entry = { class: cls, inputs: [] };
  const waiting = pendingMake(entry, { kind: '"revolute"', parent: '' }, 'solid', `${G}Joints.JointOrigin`, 'solid', 1000);
  assert.deepEqual(openAfterMake(waiting, { name: 'jo2', class: `${G}Joints.JointOrigin` }, 2000), { kind: '"revolute"', solid: 'jo2.solid' });
  assert.equal(openAfterMake(waiting, { name: 'b2', class: `${G}Solids.Box` }, 2000), null);           // another tool was applied
  assert.equal(openAfterMake(waiting, { name: 'jo2', class: `${G}Joints.JointOrigin` }, 1000 + 700000), null);   // given up
  assert.equal(openAfterSketch(waiting, { sketch: 's' }), null);                                       // a sketch drawn meanwhile does not answer it
});

test('TG-265: Surface from points offers the points file, which Insert point cloud reads and fits', () => {
  const lead = makeFirstFor(`${G}Surfaces.PointCloudSurface`, 'points', '', []);
  assert.equal(lead.class, `${G}Surfaces.InsertPointCloud`);
  assert.equal(lead.replace, true);
});

test('Rows asked as steps, one-of hints, and the typed forms folded away (TG-233, TG-241, TG-237/238, TG-226)', () => {
  assert.equal(constructionStep(`${G}Operations.ReplaceFace`, 'targetAt'), true);
  assert.equal(constructionStep(`${G}Operations.ScaleSolid`, 'about'), true);
  assert.equal(constructionStep(`${G}Operations.ScaleSolid`, 'factor'), null);
  assert.equal(constructionStep(`${G}Solids.GuidedLoft`, 'guides'), true);                    // TG-215
  assert.equal(constructionStep(`${G}Solids.GuidedLoft`, 'continuity'), false);
  assert.match(oneOfMissing(`${G}Operations.ReplaceFace`, 'plane', {}), /one of these/);
  assert.equal(oneOfMissing(`${G}Operations.ReplaceFace`, 'plane', { targetAt: '[Pick(0, 0, 0)]' }), null);
  assert.match(oneOfMissing(`${G}Operations.SplitBySurface`, 'surfaces', { surfaces: '[]' }), /one of these/);
  assert.equal(oneOfMissing(`${G}Operations.SplitBySurface`, 'surfaces', { paths: 'sk.paths' }), null);
  const rows = names => names.map(name => ({ name, type: 'Real', default: '1' }));
  const scale = groupsFor(`${G}Operations.ScaleSolid`, rows(['factor', 'factorX', 'factorY', 'factorZ']));
  assert.deepEqual(scale.map(group => [group.title, group.optional, group.rows.map(row => row.name)]), [['Non-uniform', true, ['factorX', 'factorY', 'factorZ']]]);
  const move = groupsFor(`${G}Operations.MoveCopy`, rows(['dx', 'dy', 'dz', 'axis', 'angle', 'copy', 'count', 'about', 'pivot', 'aboutSolid', 'aboutAt', 'matrix', 'solids']));
  assert.deepEqual(move.map(group => group.title), ['Turn', 'Copies', 'Axis line, matrix, more bodies']);
  assert.ok(!move.flatMap(group => group.rows.map(row => row.name)).some(name => ['dx', 'dy', 'dz'].includes(name)));     // the move stays in sight
  const tube = groupsFor(`${G}Weldments.BentTube`, [{ name: 'points', type: 'List<Point>', default: '[]' }, { name: 'path', type: 'Curve' }]);
  assert.deepEqual(tube.map(group => group.title), ['Points instead of a sketch']);
});

test('Row hints are merged row by row: a class named in batch I keeps its other rows', () => {
  assert.match(toolPromptFor(`${G}Solids.BoundaryFill`, 'at'), /face of each region/);
  assert.match(toolPromptFor(`${G}Solids.BoundaryFill`, 'solids'), /close off the space/);          // from toolPromptsHints.js
  assert.match(toolPromptFor(`${G}Weldments.TrimExtendMember`, 'body'), /run the end to/);              // from toolPromptsWeld.js
  assert.match(toolPromptFor(`${G}Weldments.TrimExtendMember`, 'faceAt'), /flat face/);
  assert.equal(toolLabelFor(`${G}Weldments.TrimExtendMember`, 'body'), 'Up to body');
});

test('TG-087 and TG-039: Offset triangles and Plastic > Boundary fill are off the ribbon (All modules and the more menu keep them)', () => {
  assert.ok(!ribbonClasses('surface').includes(`${G}Surfaces.OffsetTriangles`));
  assert.ok(!ribbonClasses('plastic').includes(`${G}Solids.BoundaryFill`));
  assert.ok(ribbonClasses('model').includes(`${G}Solids.BoundaryFill`));
  const menu = readFileSync(new URL('./src/ribbonMenu.js', import.meta.url), 'utf8');
  assert.match(menu, /Surfaces\.OffsetTriangles/);
});

test('the panel and the ribbon are wired: the buttons, the clicks and the wait for the other tool', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /sketchRowFor\(module\.class, row\.name\) && <button/);
  assert.match(form, /makeFirstFor\(module\.class, row\.name, values\[row\.name\], suggestions\)/);
  assert.match(form, /\.\.\.copiedPick\(module\.class, pickTarget\.name, next, previous\)/);
  assert.match(form, /mateSetClick\(module\.class, pickTarget\.name, previous/);
  assert.match(form, /\.\.\.CONSTRUCTION_BODIES[,\s}]/);
  assert.match(form, /constructionStep\(module\.class, row\.name\) !== null/);
  const ribbon = readFileSync(new URL('./src/Ribbon.jsx', import.meta.url), 'utf8');
  assert.match(ribbon, /window\.addEventListener\('mt-feature-added', onAdded\)/);
  assert.match(ribbon, /pendingFor\(entry, detail\.values, 'sketch', Date\.now\(\), detail\.row\)/);
});

test('a one-of pair with neither row given opens on its first row and holds the preview (Tube, live check 2026-12-09)', async () => {
  const { oneOfUnset } = await import('./src/constructionInputs.js');
  assert.equal(oneOfUnset('Geometry.Weldments.BentTube', {}), 'path');
  assert.equal(oneOfUnset('Geometry.Weldments.BentTube', { path: 'sketch1.lines[0]' }), null);
  assert.equal(oneOfUnset('Geometry.Weldments.BentTube', { points: '[p1, p2]' }), null);
  assert.equal(oneOfUnset('Geometry.Solids.Extrude', {}), null);
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /firstRow\(module\.class, steps, values, \{ inserting, oneOf: oneOfUnset\(module\.class, values\) \}\)/, 'the first step (panelRows.js)');
  assert.match(form, /oneOfUnset\(module\.class, values\) \? \[oneOfUnset/, 'counted as missing, so the preview waits');
});

test('Face distance names its two faces apart and takes one click for each; a step chosen in the history strip is the selected step (2026-12-14)', () => {
  const cls = 'Geometry.Operations.FaceDistance';
  assert.notEqual(toolLabelFor(cls, 'fromAt'), toolLabelFor(cls, 'at'));
  for (const port of ['fromAt', 'at']) { assert.equal(pickLimitFor(cls, port), 1); assert.match(toolPromptFor(cls, port), /^Click the face that/); }
  for (const other of ['SideCore', 'MouldLifter', 'WallVent', 'LivingHinge']) assert.equal(pickLimitFor(`Geometry.Operations.${other}`, 'at'), 1, other);
  assert.match(readFileSync(new URL('./src/HistoryTimeline.jsx', import.meta.url), 'utf8'), /onClick=\{\(\) => \{[^\n]*'mt-select-feature'/);
});
