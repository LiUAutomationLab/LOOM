// Tool guide TG-254 (2026-12-09): Fit curve's points (and the other rows of measured or through points) take a click in empty space: the point
// lands on the plane facing the view through the row's last point (the origin while it is empty), as SolidWorks' 3D sketch places a point in
// space on its active plane. Clicks on the model, and corner snapping, are unchanged. The arithmetic is run; the view and panel wiring is
// checked in the source.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { pickInSpaceFor, rayOnPlane, spacePlane } from './src/regionPick.js';
import { lastPick, addPick, pickSnapFor } from './src/moduleCommands.js';
import { toolPromptFor } from './src/toolPrompts.js';

const here = fileURLToPath(new URL('.', import.meta.url));
const read = file => readFileSync(join(here, file), 'utf8');

test('TG-254: a click off the model lands under the cursor on the plane facing the view through the last point', () => {
  assert.equal(pickInSpaceFor('Geometry.Curves.FitCurve', 'points'), true);
  assert.equal(pickInSpaceFor('Geometry.Curves.FitCurve', 'tolerance'), false);
  assert.equal(pickInSpaceFor('Geometry.Operations.FilletEdges', 'at'), false, 'a row that names faces or edges still needs the model');
  assert.equal(pickInSpaceFor('Geometry.Points.MovePoints', 'points'), false, 'points to move are existing points');
  const last = [0.01, 0.02, 0.03], look = [0.3, -0.5, -0.8];
  const plane = spacePlane(last, look);
  assert.deepEqual(plane.origin, last);
  assert.ok(Math.abs(Math.hypot(...plane.normal) - 1) < 1e-12);
  // a ray from the eye through the cursor: it meets the plane at the depth of the last point, on the ray (under the cursor)
  const eye = [0.5, 0.4, 0.9], direction = [-0.45, -0.3, -0.85];
  const at = rayOnPlane(eye, direction, plane);
  const offset = at.map((c, i) => c - last[i]);
  assert.ok(Math.abs(offset.reduce((sum, c, i) => sum + c * plane.normal[i], 0)) < 1e-12, 'on the plane through the last point');
  const t = (at[0] - eye[0]) / direction[0];
  at.forEach((c, i) => assert.ok(Math.abs(c - (eye[i] + t * direction[i])) < 1e-12, 'on the ray under the cursor'));
  // seen square on (Front: looking along +y), the plane is the XZ plane through the last point
  const front = spacePlane(last, [0, 1, 0]), onFront = rayOnPlane([0.05, -1, 0.07], [0, 1, 0], front);
  assert.deepEqual(onFront.map(c => Number(c.toFixed(12))), [0.05, 0.02, 0.07]);
  assert.deepEqual(spacePlane(null, [0, 0, -2]).origin, [0, 0, 0], 'an empty row: through the origin');
  assert.deepEqual(spacePlane([NaN, 0, 0], [0, 0, 1]).origin, [0, 0, 0]);
  // the row grows as before and the next click's plane follows the last point
  const text = addPick(addPick('', 'List<Point>', [0, 0, 0]), 'List<Point>', at);
  assert.deepEqual(lastPick(text).map(c => Number(c.toFixed(6))), at.map(c => Number(c.toFixed(6))));
  assert.equal(pickSnapFor('Geometry.Curves.FitCurve', 'points'), 'vertex', 'a click near a corner still snaps to it');
});

// The class of the bug: every curve made through a list of clicked points takes points in space; every class named exists with that row.
test('TG-254: every curve through clicked points takes a point in space', () => {
  const library = join(here, '..', 'model_library', 'Standard Library', 'Geometry');
  const rowsOf = file => [...readFileSync(file, 'utf8').matchAll(/parameter List<Point> (\w+)/g)].map(match => match[1]);
  for (const name of readdirSync(join(library, '04Curves')).filter(file => file.endsWith('.mt') && file !== 'EdgeThroughPoints.mt')      /* its points lie on a neighbour's edge: never in space */) {
    if (rowsOf(join(library, '04Curves', name)).includes('points')) assert.ok(pickInSpaceFor(`Geometry.Curves.${name.slice(0, -3)}`, 'points'), `${name} points`);
  }
  for (const [folder, name] of [['04Curves', 'FitCurve'], ['04Curves', 'InterpolatedCurve'], ['04Curves', 'Polyline'], ['04Curves', 'PolylineSegments'], ['04Curves', 'RoundedPolyline'],
    ['05Profiles', 'ClosedPolygonProfile'], ['10Surfaces', 'PointCloudSurface']]) {
    assert.ok(rowsOf(join(library, folder, `${name}.mt`)).includes('points'), `${name} has a points row`);
    assert.ok(pickInSpaceFor(name, 'points'), name);
  }
  assert.match(toolPromptFor('Geometry.Curves.FitCurve', 'points'), /off the model a point lands on the plane facing you through the last one/);
});

test('TG-254: the view takes the miss only for such a row, and only for the click and its hover dot', () => {
  const view = read('src/ThreeWireframe.jsx'), form = read('src/ModuleForm.jsx');
  assert.match(view, /if \(!hit\) \{[^\n]*TG-254[^\n]*\r?\n\s*if \(!space \|\| !pickSpace\) return null;/);
  assert.match(view, /spacePlane\(pickSpace\.at, \[look\.x, -look\.z, look\.y\]\)/);
  assert.equal((view.match(/pickPoint\(event, \{ space: true \}\)/g) || []).length, 2, 'the hover dot and the click; the context menu, double click and pick modes do not');
  assert.match(view, /pickSpace = pointPick && event\.detail\?\.space \? \{ at: event\.detail\.space\.at \|\| null \} : null;/);
  assert.match(view, /found\.kind === 'region' \|\| found\.kind === 'space'\) return null;/, 'no face or edge to light for a point in space');
  assert.match(form, /space: pickInSpaceFor\(module\.class, pickTarget\.name\) \? \{ at: lastPick\(values\[pickTarget\.name\]\) \} : null/);
  assert.match(form, /new CustomEvent\('mt-pick-space', \{ detail: \{ at: lastPick\(spaceText\) \} \}\)/);
  assert.match(form, /event\.detail\.kind === 'space' \? 'in space/);
});
