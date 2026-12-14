// Construction geometry drawn from the build's trace, never from model outputs. Run: node test-construction-geometry.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { constructionItems, isShown, linesOf, withConstruction, displayOf } from './src/constructionGeometry.js';

const c = (x, y, z) => ({ coordinates: [x, y, z] });
const TRACE = [
  { instance_path: 'make_output', outputs: {} },
  { instance_path: 'make_output.origin', outputs: { point: c(0, 0, 0) } },
  { instance_path: 'make_output.roundedA', outputs: { points: [c(1, 0, 0), c(0, 1, 0)], profile: { points: [c(1, 0, 0), c(0, 1, 0), c(-1, 0, 0)], closed: true } } },
  { instance_path: 'make_output.roundedB', outputs: { points: [c(2, 0, 0)], profile: { points: [c(2, 0, 0), c(3, 0, 0), c(3, 1, 0)], closed: true } } },
  { instance_path: 'make_output.top', outputs: { plane: { origin: [0, 0, 0], normal: [0, 0, 1] } } },
  { instance_path: 'make_output.ln', outputs: { line: { startPoint: c(0, 0, 0), endPoint: c(0, 0, 1) } } },
  { instance_path: 'make_output.sk', outputs: { profile: { points: [], samples: [] }, path: { points: [c(0, 0, 0), c(1, 1, 0)] }, paths: [], plane: { origin: [0, 0, 0], normal: [0, 0, 1] } } },
  { instance_path: 'make_output.block', outputs: { solid: { volume: 1, area: 6, closed: true } } },
  { instance_path: 'make_output.roundedA.outline', outputs: { profile: { points: [c(9, 9, 9), c(8, 8, 8)] } } },   // inside a module: not drawn on its own
];
const MODULES = [
  { name: 'origin', class: 'Geometry.Points.PointXYZ', bindings: {}, exposed: true },
  { name: 'roundedA', class: 'Geometry.Profiles.RoundedRectangleProfile', bindings: {} },
  { name: 'roundedB', class: 'Geometry.Profiles.RoundedRectangleProfile', bindings: {} },
  { name: 'top', class: 'Geometry.Planes.StandardPlane', bindings: {} },
  { name: 'ln', class: 'Geometry.Curves.TwoPointLine', bindings: { startPoint: 'origin.point', endPoint: 'roundedA.points[0]' } },   // a line to a profile's corner does not absorb it
  { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'top.plane' } },
  { name: 'block', class: 'Geometry.Solids.ExtrudeClosedProfile', bindings: { profile: 'roundedB.profile', plane: 'top.plane' } },
];
const items = constructionItems(TRACE, MODULES, new Set(['origin']));
const by = name => items.find(item => item.module === name);

test('every unused profile, plane, line and sketch is found, with its kind; outputs, solids and module insides are not', () => {
  assert.deepEqual(items.map(item => [item.module, item.kind, item.used]),
    [['roundedA', 'profiles', false], ['roundedB', 'profiles', true], ['top', 'planes', true], ['ln', 'lines', false], ['sk', 'sketches', false]]);
  assert.equal(by('roundedA').points.length, 0, "a profile's corner points are part of it");
  assert.deepEqual(by('roundedA').curves[0].at(-1), [1, 0, 0], 'a closed profile closes its loop');
  assert.deepEqual(by('sk').curves, [[[0, 0, 0], [1, 1, 0]]], 'an open sketch draws its path, not its plane');
});

test('a used profile hides; settings hide kinds or single features, and shown wins', () => {
  assert.equal(isShown(by('roundedA')), true);
  assert.equal(isShown(by('roundedB')), false, 'the extrusion stands for it');
  assert.equal(isShown(by('roundedA'), { hide_construction: ['profiles'] }), false);
  assert.equal(isShown(by('roundedA'), { hidden: ['roundedA'] }), false);
  assert.equal(isShown(by('roundedB'), { shown: ['roundedB'], hide_construction: ['profiles'] }), true);
});

test('the wireframe gains construction curves and points; a hidden kind of declared points is taken out too', () => {
  const wireframe = { curves: [{ id: 'geometry_mt_outputs.x', points: [[0, 0, 0], [1, 0, 0]] }], points: [{ id: 'geometry_mt_outputs.origin[0]', coordinates: [0, 0, 0] }] };
  const shown = withConstruction(wireframe, items, {});
  assert.deepEqual(shown.curves.map(row => row.id), ['geometry_mt_outputs.x', 'construction:roundedA:0', 'construction:ln:0', 'construction:sk:0']);
  assert.equal(withConstruction(wireframe, items, { hide_construction: ['points'], explicit: true }).points.length, 0);
  assert.ok(withConstruction(wireframe, items, { hide_construction: ['points'] }).points.length > 0, 'a model that chose nothing keeps its declared points');
  assert.ok(withConstruction(wireframe, items, {}, ['roundedB']).curves.some(row => row.id === 'construction:roundedB:0'), 'picked in the Browser: drawn');
  assert.equal(withConstruction(wireframe, [], {}), wireframe, 'nothing to add: the same object, so nothing redraws');
  assert.equal(linesOf(items, ['top'])[0].length, 5, 'a plane is a closed square');
});

test('the file settings are read safely', () => {
  assert.deepEqual(displayOf({ display: { hide_construction: ['planes', 'bodies'], hidden: ['a'] } }), { hide_construction: ['planes'], hidden: ['a'], shown: [], explicit: false });
  assert.deepEqual(displayOf(null), { hide_construction: ['sketches', 'profiles', 'curves', 'lines', 'planes', 'points'], hidden: [], shown: [], explicit: false }, 'nothing known: all hidden');
});
