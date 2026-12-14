import assert from 'node:assert/strict';
import test from 'node:test';
import { prefillBindings } from './src/commandMap.js';
import { suggestionsFor } from './src/moduleCommands.js';

const catalog = [{ class: 'Geometry.Points.PointXYZ', outputs: [{ name: 'point', type: 'Point' }] }];
const modules = [{ name: 'cupCenter', class: 'Geometry.Points.PointXYZ' }, { name: 'cupTop', class: 'Geometry.Points.PointXYZ' }];

// Points are clicked, not guessed from the model's newest points (tool audit 2026-11-21, fix 1): the guesses were nearly always unrelated
// (a Gusset through the origin, a column's head and a point beside its foot) and the rows looked done.
test('the two points of a line are left to click: not the newest points of the model', () => {
  const line = { inputs: [{ name: 'startPoint', type: 'Point', required: true, kind: 'geometry' }, { name: 'endPoint', type: 'Point', required: true, kind: 'geometry' }] };
  assert.deepEqual(prefillBindings(line, suggestionsFor(modules, catalog, [])), {});
});

test('the one point of a part made on its own starts at the origin; a point on a body is clicked', () => {
  const points = [{ type: 'Point', text: 'Origin.O' }, { type: 'Point', text: 'cupTop.point' }, { type: 'Solid', text: 'plate.solid' }];
  const box = { class: 'Geometry.Solids.Box', inputs: [{ name: 'corner', type: 'Point', required: true }] };
  assert.deepEqual(prefillBindings(box, points), { corner: 'Origin.O' });
  const tapped = { class: 'Hardware.TappedHole', inputs: [{ name: 'solid', type: 'Solid', required: true }, { name: 'at', type: 'Point', required: true }] };
  assert.deepEqual(prefillBindings(tapped, points), { solid: 'plate.solid' }, 'where on the plate is a click');
  const gusset = { class: 'Geometry.Weldments.Gusset', inputs: ['corner', 'alongA', 'alongB'].map(name => ({ name, type: 'Point', required: true })) };
  assert.deepEqual(prefillBindings(gusset, points), {}, 'three points: all clicked (the origin for each would make nothing)');
  const spline = { class: 'Geometry.Curves.SplineCurve', inputs: [{ name: 'points', type: 'List<Point>', required: true }] };
  assert.deepEqual(prefillBindings(spline, points), {});
  assert.deepEqual(prefillBindings(box, [{ type: 'Point', text: 'cupTop.point' }]), {}, 'no origin in the model: nothing guessed');
});

test('bodies selected before Union fill target, tool and the tools list (hand build item 22)', async () => {
  const { selectionBindings } = await import('./src/commandMap.js');
  const union = { inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }, { name: 'tools', type: 'List<Solid>', required: false }] };
  const suggestions = ['base', 'boss', 'rib', 'pin'].map(name => ({ type: 'Solid', text: `${name}.solid` }));
  assert.deepEqual(selectionBindings(union, ['base', 'boss', 'rib', 'pin'], suggestions), { target: 'base.solid', tool: 'boss.solid', tools: '[rib.solid, pin.solid]' });
  assert.deepEqual(selectionBindings(union, ['base', 'boss'], suggestions), { target: 'base.solid', tool: 'boss.solid' });
  assert.deepEqual(selectionBindings(union, ['base'], suggestions), {}, 'one body selected leaves the usual prefill');
  assert.deepEqual(selectionBindings({ inputs: [{ name: 'target', type: 'Solid' }] }, ['base', 'boss'], suggestions), {}, 'only commands with a list of solids');
});

test('an extrude of a sketch takes the sketch plane, not the newest plane (hand build item 23)', () => {
  const extrude = { inputs: [{ name: 'profile', type: 'ClosedProfile', required: true }, { name: 'plane', type: 'Plane', required: true }] };
  const suggestions = [{ type: 'Plane', text: 'Sketch1.plane' }, { type: 'ClosedProfile', text: 'Sketch1.profile' }, { type: 'Plane', text: 'Origin.XY' }];
  assert.deepEqual(prefillBindings(extrude, suggestions), { profile: 'Sketch1.profile', plane: 'Sketch1.plane' });
});

test('an offset plane starts from the newest plane, even one a sketch already reads (hand build item 17)', () => {
  const offset = { inputs: [{ name: 'plane', type: 'Plane', required: true }] };
  const suggestions = [{ type: 'Plane', text: 'Origin.YZ' }, { type: 'Plane', text: 'Origin.XY' }, { type: 'Plane', text: 'plane_xz.plane', consumed: true }, { type: 'Plane', text: 'Sketch1.plane', consumed: true }];
  assert.deepEqual(prefillBindings(offset, suggestions), { plane: 'Sketch1.plane' });
});

test('origin names typed short become their references (hand build item 33)', async () => {
  const { originAlias } = await import('./src/moduleCommands.js');
  assert.equal(originAlias('XY', 'Plane'), 'Origin.XY');
  assert.equal(originAlias('zx plane', 'Plane'), 'Origin.XZ');
  assert.equal(originAlias('Origin YZ', 'Plane'), 'Origin.YZ');
  assert.equal(originAlias('Z axis', 'Line'), 'Origin.Z');
  assert.equal(originAlias('origin', 'Point'), 'Origin.O');
  assert.equal(originAlias('plane_xz.plane', 'Plane'), 'plane_xz.plane');
  assert.equal(originAlias('XY', 'Length'), 'XY', 'only for the matching type');
});

test('Union takes the earlier body as target and the newer as tool; a mirror starts on the YZ plane (hand build item 40)', () => {
  const union = { class: 'Geometry.Boolean.BooleanUnion', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }] };
  const solids = [{ type: 'Solid', text: 'extrude1.solid' }, { type: 'Solid', text: 'extrude2.solid' }];
  assert.deepEqual(prefillBindings(union, solids), { target: 'extrude1.solid', tool: 'extrude2.solid' });
  const mirror = { class: 'Geometry.Operations.MirrorFeature', inputs: [{ name: 'feature', type: 'Solid', required: true }, { name: 'plane', type: 'Plane', required: true }] };
  assert.equal(prefillBindings(mirror, [...solids, { type: 'Plane', text: 'angle1.plane' }]).plane, 'Origin.YZ');
});

test('Union with three or more separate bodies joins them all, earliest first (hand build item 47)', () => {
  const union = { class: 'Geometry.Boolean.BooleanUnion', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }, { name: 'tools', type: 'List<Solid>' }] };
  const bodies = ['disc', 'barTop', 'barBottom'].map(name => ({ type: 'Solid', text: `${name}.solid` }));
  assert.deepEqual(prefillBindings(union, bodies), { target: 'disc.solid', tool: 'barTop.solid', tools: '[barBottom.solid]' });
  assert.deepEqual(prefillBindings(union, bodies.slice(0, 2)), { target: 'disc.solid', tool: 'barTop.solid' }, 'two bodies: just the two');
  const used = [{ type: 'Solid', text: 'old.solid', consumed: true }, ...bodies];
  assert.deepEqual(prefillBindings(union, used).tools, '[barBottom.solid]', 'a body a later feature already uses is left out');
});

test('bodies selected for a Union replace its default list of every body', async () => {
  const { insertBindings } = await import('./src/commandMap.js');
  const union = { class: 'Geometry.Boolean.BooleanUnion', inputs: [{ name: 'target', type: 'Solid', required: true }, { name: 'tool', type: 'Solid', required: true }, { name: 'tools', type: 'List<Solid>' }] };
  const bodies = ['a', 'b', 'c'].map(name => ({ type: 'Solid', text: `${name}.solid` }));
  assert.deepEqual(insertBindings(union, bodies, null, ['a', 'c']), { target: 'a.solid', tool: 'c.solid' });
  assert.deepEqual(insertBindings(union, bodies), { target: 'a.solid', tool: 'b.solid', tools: '[c.solid]' });
});
