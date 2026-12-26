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
  assert.deepEqual(displayOf({ display: { hide_construction: ['planes', 'bodies'], hidden: ['a'] } }), { hide_construction: ['planes'], hidden: ['a'], shown: [], explicit: false, hidden_bodies: [] });
  assert.deepEqual(displayOf({ display: { hidden_bodies: ['body2'] } }).hidden_bodies, ['body2'], 'bodies hidden in 3D are kept in the file (64aae154)');
  assert.deepEqual(displayOf(null), { hide_construction: ['sketches', 'profiles', 'curves', 'lines', 'planes', 'points'], hidden: [], shown: [], explicit: false, hidden_bodies: [] }, 'nothing known: all hidden');
});

test('an unused plane left behind is put away once the model has a body, unless it was just made or its eye is on', () => {
  const plane = { origin: [0, 0, 0], normal: [0, 0, 1] }, solid = { volume: 1e-6, area: 1e-3 };
  const trace = [{ instance_path: 'make_output.P1', outputs: { plane } }, { instance_path: 'make_output.block', outputs: { solid } }, { instance_path: 'make_output.P2', outputs: { plane } }];
  const modules = [{ name: 'P1', class: 'Geometry.Planes.OffsetPlane', bindings: {} }, { name: 'block', class: 'Geometry.Solids.Box', bindings: {}, outputs: [{ name: 'solid', type: 'Solid' }] }, { name: 'P2', class: 'Geometry.Planes.OffsetPlane', bindings: {} }];
  const none = { hide_construction: ['planes'], hidden: [], shown: [], explicit: false }, drawn = (fresh, display = none) =>
    constructionItems(trace, modules, new Set(), new Set(['P1', 'P2']), { fresh }).filter(row => isShown(row, display)).map(row => row.module);
  assert.deepEqual(drawn(false), [], 'a saved file: no stray plane');
  assert.deepEqual(drawn(true), ['P2'], 'the plane just made is there to sketch on');
  assert.deepEqual(drawn(false, { ...none, shown: ['P1'] }), ['P1'], 'its eye shows it');
});

test('an unused plane is drawn once, has no output row of its own, and its step\'s eye hides it', async () => {
  const { datumModules, previewOutputGroups } = await import('./src/previewOutputs.js');
  const provenance = name => ({ producer_method_instance_id: 'make_output', instance_path: `make_output.${name}`, output_port: 'plane', element_type: 'Plane', datum: true });
  const wire = { points: [], curves: ['plane_a', 'plane_b'].map(name => ({ id: `out.${name}`, label: name, points: [[0, 0, 0], [1, 0, 0]], provenance: provenance(name) })) };
  assert.deepEqual(previewOutputGroups(wire), [], 'no row called plane for the two of them');
  const plane = { origin: [0, 0, 0], normal: [0, 0, 1] };
  const trace = ['plane_a', 'plane_b'].map(name => ({ instance_path: `make_output.${name}`, outputs: { plane } }));
  const rows = constructionItems(trace, ['plane_a', 'plane_b'].map(name => ({ name, class: 'Geometry.Planes.PlaneFromFace', bindings: {} })), new Set(['plane_b']), datumModules(wire));
  assert.deepEqual(rows.map(row => [row.module, row.datum]), [['plane_a', true], ['plane_b', true]], 'also a plane given out by name: its eye is on its row');
  const nothingChosen = { hide_construction: ['sketches', 'profiles', 'curves', 'lines', 'planes', 'points'], hidden: [], shown: [], explicit: false };
  assert.equal(withConstruction(wire, rows, nothingChosen), wire, 'drawn as before, and only once');
  assert.deepEqual(withConstruction(wire, rows, { ...nothingChosen, hidden: ['plane_a'] }).curves.map(row => row.id), ['out.plane_b']);
  assert.deepEqual(withConstruction(wire, rows, { ...nothingChosen, explicit: true }).curves, [], 'the Planes switch of the toolbar takes both');
});

test('a picture to model over is drawn whatever kinds are hidden, until its own eye hides it; no plane square is drawn for it', async () => {
  const { shownPictures } = await import('./src/constructionGeometry.js');
  const picture = { origin: [0, 0.06, 0], normal: [0, -1, 0], u: [1, 0, 0], width: 0.2, height: 0, source: 'text:FRONT', opacity: 0.5 };
  const rows = constructionItems([{ instance_path: 'make_output.front', outputs: { plane: { origin: picture.origin, normal: picture.normal, picture }, width: 0.2 } }],
    [{ name: 'front', class: 'Geometry.Decals.PicturePlane', bindings: {} }, { name: 'sk', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'front.plane' } }]);
  assert.deepEqual(rows.map(row => [row.kind, row.planes.length]), [['pictures', 0]]);
  const hideAll = { hide_construction: ['sketches', 'profiles', 'curves', 'lines', 'planes', 'points'], explicit: true };
  assert.deepEqual(shownPictures(rows, hideAll).map(row => [row.id, row.width]), [['picture:front:0', 0.2]]);
  assert.deepEqual(shownPictures(rows, { hidden: ['front'] }), []);
  assert.equal(withConstruction({ curves: [], points: [] }, rows, {}).curves.length, 0);
});
