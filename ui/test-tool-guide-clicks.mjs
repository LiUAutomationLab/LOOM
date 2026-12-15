// Tool guide audit batch F (2026-12-09): typed coordinates and directions became a click or a drag. The pure rules (clickPlacement.js,
// lengthDirection.js, useMoveArrow.bodyMiddle), the pick rules they feed (moduleCommands.js), the row hints, the ribbon, and source checks for the
// wiring in ModuleForm and LibraryWorkspace. The classes' own builds are tested in tests/test_tool_guide_clicks.py.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { clickRowRole, coordinateTriple, coordinatesOf, nextCoordinateRow, facePlaced, originFillText, originWantType, planeOfVectors, PLANE_VECTORS, pointsOutputFor, leadBindings, lengthTriplesFor, SERIES_LEADS } from './src/clickPlacement.js';
import { readTriple, chooseDirection, setDistance, alongEdge, reversed, arrowBody, tripleChoices, shownKey } from './src/lengthDirection.js';
import { bodyMiddle } from './src/useMoveArrow.js';
import { pickOnlyFor, pickLimitFor, pickSnapFor, pickKeepsDirection, axisPickRole, pickLabelFor } from './src/moduleCommands.js';
import { toolPromptFor, toolLabelFor } from './src/toolPrompts.js';
import * as hints from './src/toolPromptsHints.js';
import { COMMAND_TABS } from './src/commandMap.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const ops = name => `Geometry.Operations.${name}`;
const mm = { units: 'mm', decimals: 2 };

// TG-146, 151, 152, 156, 117, 216, 026: the face click is the first step; the typed position waits under More
test('Boss, Snap hook, Lip, Groove, Hole and Sprocket take one click on a face where they go', () => {
  for (const cls of [ops('Boss'), ops('SnapHook'), ops('Lip'), ops('Groove'), ops('HoleSolid'), 'Geometry.Solids.Sprocket']) {
    assert.ok(facePlaced(cls), cls);
    assert.equal(pickOnlyFor(cls, 'at'), 'face', cls);       // only a face takes the click, with its normal
    assert.equal(pickLimitFor(cls, 'at'), 1, cls);           // another click moves it
    assert.ok(pickKeepsDirection(cls, 'at'), cls);
    assert.equal(clickRowRole(cls, 'at'), 'step', cls);
    assert.match(toolPromptFor(cls, 'at'), /^Click the face/, cls);
    assert.notEqual(pickLabelFor(cls, 'at'), null);
    assert.match(toolLabelFor(cls, 'at'), /face/i, cls);
  }
  assert.equal(clickRowRole(ops('Lip'), 'x'), 'typed');     // under More, unless an older module has it typed
  assert.equal(clickRowRole('Geometry.Solids.Sprocket', 'cx'), 'typed');
  assert.equal(clickRowRole('Geometry.Solids.Sprocket', 'onSolid'), 'more');   // the click fills it
  assert.equal(pickSnapFor(ops('HoleSolid'), 'at'), 'centre');   // inside a round face: its centre, as Hole does
  assert.equal(clickRowRole(ops('Lip'), 'sizeX'), null);         // sizes keep the panel's own rule
});

test('the row hints of these classes keep the hints written for their other rows', () => {
  for (const [cls, rows] of Object.entries(hints.PROMPTS)) {
    if (!['Boss', 'SnapHook', 'Lip', 'Groove', 'HoleSolid', 'Sprocket', 'HollowTube', 'BoltCircle', 'LinePoints', 'RectangleProfile2', 'RoundedRectangleProfile'].includes(cls)) continue;
    for (const [row, text] of Object.entries(rows)) if (!['x', 'y', 'z', 'cx', 'cy', 'cz', 'x1', 'y1', 'z1', 'x2', 'y2', 'z2', 'centerX', 'centerY', 'centerZ', 'startX', 'startY', 'startZ', 'ox', 'oy', 'oz', 'plane'].includes(row))
      assert.equal(toolPromptFor(cls, row), text, `${cls}.${row}`);
  }
  assert.ok(toolPromptFor('Geometry.Solids.HollowTube', 'radius'));   // HollowTube's radius hint is still there
});

// TG-024, 076, 278, 115, 119, 168, 176, 178: a click fills the open row's x, y and z
test('a click fills a triple of typed coordinates, and a tube moves on from its start to its end', () => {
  const start = coordinateTriple('Geometry.Solids.HollowTube', 'y1'), end = coordinateTriple('Geometry.Solids.HollowTube', 'z2');
  assert.deepEqual(start.fields, ['x1', 'y1', 'z1']);
  assert.deepEqual(end.fields, ['x2', 'y2', 'z2']);
  assert.equal(nextCoordinateRow('Geometry.Solids.HollowTube', start.index), 'x2');
  assert.equal(nextCoordinateRow('Geometry.Solids.HollowTube', end.index), null);
  assert.equal(coordinateTriple('Geometry.Points.BoltCircle', 'centerX').snap, 'centre');
  assert.equal(coordinateTriple('Geometry.Points.PointXYZ', 'z').snap, 'vertex');
  assert.ok(coordinateTriple('Geometry.Points.LinePoints', 'startY'));
  assert.ok(coordinateTriple('Geometry.Profiles.RectangleProfile2', 'ox'));
  assert.ok(coordinateTriple('Geometry.Profiles.RoundedRectangleProfile', 'centerZ'));
  assert.equal(coordinateTriple('Geometry.Points.LinePoints', 'stepX'), null);       // the step is typed
  assert.deepEqual(coordinatesOf(['x', 'y', 'z'], [0.04, -0.0125, 0], metres => `${metres * 1000} mm`), { x: '40 mm', y: '-12.5 mm', z: '0 mm' });
  assert.match(toolPromptFor('Geometry.Points.PointXYZ', 'x'), /^Click a corner, edge or face/);
  assert.match(toolPromptFor('Geometry.Solids.HollowTube', 'x2'), /the end/);
});

test('Rectangle\'s plane is a click on an origin plane: the tiles light up and the click writes "XY"', () => {
  assert.equal(originWantType('PlaneSelection'), 'Plane');
  assert.equal(originWantType('Point'), 'Point');
  assert.equal(originFillText('PlaneSelection', 'Origin.XZ'), '"XZ"');
  assert.equal(originFillText('PlaneSelection', 'Origin.Z'), null);      // an axis is no plane
  assert.equal(originFillText('Plane', 'Origin.XY'), 'Origin.XY');       // a Plane row takes the origin item as before
});

test('Rounded rectangle: Lies in names the plane of its u and v vectors, which wait under More', () => {
  const defaults = { ux: '1', uy: '0', uz: '0', vx: '0', vy: '0', vz: '1' };
  assert.equal(planeOfVectors({}, defaults), 'XZ');
  assert.equal(planeOfVectors(PLANE_VECTORS.XY, defaults), 'XY');
  assert.equal(planeOfVectors({ ...PLANE_VECTORS.YZ }, defaults), 'YZ');
  assert.equal(planeOfVectors({ ux: '0.7', uy: '0.7' }, defaults), 'other');
  assert.equal(clickRowRole('Geometry.Profiles.RoundedRectangleProfile', 'vz'), 'more');
});

// TG-108, 109, 219, 225, 231: three lengths read as a Direction and a Distance
test('a move of three lengths reads as a way and a distance, and writes them back', () => {
  const fields = ['dx', 'dy', 'dz'], defaults = { dx: '0 m', dy: '0 m', dz: '0 m' };
  assert.equal(readTriple(fields, {}, defaults, 'mm').key, 'none');
  assert.equal(shownKey(readTriple(fields, {}, defaults, 'mm')), '+x');
  const up = readTriple(fields, { dz: '-30 mm' }, defaults, 'mm');
  assert.equal(up.key, '-z');
  assert.ok(Math.abs(up.distance - 0.03) < 1e-12);
  assert.deepEqual(chooseDirection(fields, up, '+y', mm), { dx: '0 mm', dy: '30 mm', dz: '0 mm' });
  assert.deepEqual(setDistance(fields, up, 0.05, mm), { dx: '0 mm', dy: '0 mm', dz: '-50 mm' });
  assert.deepEqual(setDistance(fields, readTriple(fields, {}, defaults, 'mm'), 0.02, mm), { dx: '20 mm', dy: '0 mm', dz: '0 mm' });   // nothing set: along +X
  assert.deepEqual(reversed(fields, up, mm), { dx: '0 mm', dy: '0 mm', dz: '30 mm' });
  const edge = alongEdge(fields, readTriple(fields, { dx: '10 mm' }, defaults, 'mm'), [3, 4, 0], mm);
  assert.deepEqual(edge, { dx: '6 mm', dy: '8 mm', dz: '0 mm' });
  const slanted = readTriple(fields, edge, defaults, 'mm');
  assert.equal(slanted.key, 'vector');
  assert.ok(tripleChoices(slanted).some(choice => choice.key === 'vector' && /0\.6, 0\.8, 0/.test(choice.label)));
  assert.ok(tripleChoices(slanted).some(choice => choice.key === 'edge'));
  assert.equal(readTriple(fields, { dx: 'w / 2' }, defaults, 'mm').key, 'custom');   // an expression: shown as three lengths (Custom)
  assert.equal(readTriple(fields, { dx: '15' }, defaults, 'mm').distance, 0.015);   // a bare number is in the document's unit
});

test('the move and pattern tools have their direction rows, and their three lengths wait under More', () => {
  for (const [cls, count] of [[ops('TranslateSolid'), 1], [ops('PlaceSolid'), 1], [ops('PlaceSolids'), 1], [ops('LinearPattern'), 1], [ops('RectangularPattern'), 2]]) {
    assert.equal(lengthTriplesFor(cls).length, count, cls);
    for (const triple of lengthTriplesFor(cls)) for (const name of triple.fields) assert.equal(clickRowRole(cls, name), 'more', `${cls}.${name}`);
  }
  assert.equal(lengthTriplesFor('Geometry.Operations.LinearFeaturePattern').length, 0);   // its direction is a Real triple: directionControl.js
  assert.equal(arrowBody({ solid: 'plate.solid' }), 'plate');
  assert.equal(arrowBody({ solids: '[wheel.solid, fork.solid]' }), 'wheel');
  assert.equal(arrowBody({}), null);
});

test('the arrow starts at the middle of the body\'s mesh, or nowhere known', () => {
  const links = new Map([['body:algorithm.plate', 7]]);
  assert.deepEqual(bodyMiddle('plate', links, [{ id: 7, bounds: [0, 0, 0, 0.04, 0.02, 0.01] }]), [0.02, 0.01, 0.005]);
  assert.equal(bodyMiddle('other', links, [{ id: 7, bounds: [0, 0, 0, 1, 1, 1] }]), null);
});

// TG-109: Place many's hinge is a click, as on Place
test('Place many takes its hinge by a click', () => {
  assert.equal(axisPickRole(ops('PlaceSolids'), 'axisAt'), 'step');
  assert.equal(axisPickRole(ops('PlaceSolids'), 'axisSolid'), 'more');
  assert.equal(pickLimitFor(ops('PlaceSolids'), 'axisAt'), 1);
  assert.match(toolPromptFor(ops('PlaceSolids'), 'axisAt'), /hole rim/);
});

// TG-115, 116, 119: the point tools lead into a hole or fastener series
test('Bolt circle, Line of points and Grid lead into a series at their points', () => {
  assert.equal(pointsOutputFor('Geometry.Points.BoltCircle'), 'points');
  assert.equal(pointsOutputFor('Geometry.Points.LinePoints'), 'points');
  assert.equal(pointsOutputFor('Geometry.Points.RectangularGrid'), 'all');        // its one flat list (the class's new output)
  assert.deepEqual(leadBindings('Geometry.Points.RectangularGrid', 'grid1'), { at: 'grid1.all' });
  assert.equal(leadBindings('Geometry.Points.PointXYZ', 'p'), null);
  assert.deepEqual(SERIES_LEADS.map(lead => lead.class.split('.').pop()), ['IsoHoleSeries', 'IsoTappedHoleSeries', 'IsoFastenerSeries']);
  assert.match(read('../model_library/Standard Library/Geometry/02Points/RectangularGrid.mt'), /output List<Point> all source (?:steps|algorithm)\.all;/);
});

test('the ribbon: one Round tube (Solid), and the tips say to click', () => {
  const where = [];
  for (const tab of COMMAND_TABS) for (const panel of tab.panels) for (const command of panel.commands) if (command.class === 'Geometry.Solids.HollowTube') where.push(tab.id);
  assert.deepEqual(where, ['model']);   // the Solid tab (id model), with Beam and Shaped tube
  const tipOf = cls => COMMAND_TABS.flatMap(tab => tab.panels.flatMap(panel => panel.commands)).filter(command => command.class === cls).map(command => command.tip);
  for (const cls of ['Geometry.Solids.HollowTube', 'Geometry.Solids.Sprocket', ops('HoleSolid'), ops('Boss'), ops('Lip'), ops('Groove'), ops('SnapHook'), 'Geometry.Points.PointXYZ', 'Geometry.Points.BoltCircle', 'Geometry.Points.LinePoints'])
    for (const tip of tipOf(cls)) assert.match(tip, /Click/, cls);
  for (const cls of [ops('TranslateSolid'), ops('LinearPattern'), ops('PlaceSolid'), ops('PlaceSolids')]) for (const tip of tipOf(cls)) assert.match(tip, /drag the arrow/, cls);
});

test('the panel and the workspace are wired to these rows (source check)', () => {
  const form = read('./src/ModuleForm.jsx'), workspace = read('./src/LibraryWorkspace.jsx'), commands = read('./src/moduleCommands.js');
  assert.match(form, /<PlacementRows cls=\{module\.class\}/);
  assert.match(form, /useCoordinateClick\(\{ cls: module\.class, active, visible, pickTarget/);
  assert.match(form, /clickRowRole\(module\.class, row\.name\)/);
  assert.match(form, /originFillText\(row\.type, event\.detail\.name\)/);
  assert.match(workspace, /useMoveArrow\(\{ active, meshes: geometry\?\.wireframe\?\.meshes, links: sourceLinks\.byKey \}\)/);
  assert.match(commands, /\.\.\.FACE_PLACED_CLASSES\]\)/);
  for (const name of ['Lip', 'Groove', 'HoleSolid']) assert.match(read(`../model_library/Standard Library/Geometry/07Operations/${name}.mt`), /parameter List<Point> at default \[\];/, name);
  assert.match(read('../model_library/Standard Library/Geometry/06Solids/Sprocket.mt'), /parameter Solid onSolid optional;/);
});
