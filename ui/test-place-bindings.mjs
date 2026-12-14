// Audit AS-014 (2026-12-09): one statement per inserted component. A part is placed by four optional bindings on its own module
// (placeDx, placeDy, placeDz, placeAngle; src/placeBindings.js, mtstudio/language/mt_place.py): the Browser row reads them first (then an older
// PlaceSolid), the code view's warnings take them on a class that makes a solid, and a flat drag of such a part is written into them.
import assert from 'node:assert/strict';
import test from 'node:test';
import { hasPlace, isPlacePort, placeBindings, placeTransform, placeableRow } from './src/placeBindings.js';
import { assemblyTree, fromRecord } from './src/assemblyTree.js';
import { indexSource, localDiagnostics } from './src/mtSymbols.js';
import { dropWritesPlace } from './src/partTriad.js';

test('the place bindings read as a transform and are written from one', () => {
  assert.deepEqual(placeTransform({ placeDx: '100 mm', placeAngle: ' 90 deg ', solid: 'x.solid' }), { dx: '100 mm', angle: '90 deg' });
  assert.deepEqual(placeTransform({}), {});
  assert.equal(hasPlace({ placeDz: '5 mm' }), true);
  assert.equal(hasPlace({ dx: '5 mm' }), false);
  assert.deepEqual(placeBindings({ dx: '100 mm', dy: '', angle: '90 deg' }), { placeDx: '100 mm', placeAngle: '90 deg' });
  assert.equal(isPlacePort('placeAngle'), true);
  assert.equal(isPlacePort('angle'), false);
});

test('the Browser row reads the bindings first, then a PlaceSolid', () => {
  const modules = [
    { name: 'cup', class: 'Kitchen.Cup', bindings: { placeDx: '100 mm', placeAngle: '90 deg' } },
    { name: 'mug', class: 'Kitchen.Cup', bindings: {} },
    { name: 'mug_place_solid', class: 'Geometry.Operations.PlaceSolid', bindings: { solid: 'mug.solid', dy: '50 mm' } },
  ];
  const rows = Object.fromEntries(assemblyTree(modules).components.map(row => [row.module.name, row]));
  assert.equal(rows.cup.placement, 'cup');
  assert.deepEqual(rows.cup.transform, { dx: '100 mm', angle: '90 deg' });
  assert.match(rows.cup.note, /at 100, 0, 0 mm, 90°/);
  assert.equal(rows.cup.state, 'placed');
  assert.equal(rows.mug.placement, 'mug_place_solid');
  assert.match(rows.mug.note, /at 0, 50, 0 mm/);
  const record = { components: [{ name: 'cup', class: 'Kitchen.Cup', state: 'placed', count: 1, holds: [] }] };
  assert.equal(fromRecord(record, modules).components[0].placement, 'cup');
});

test('the code view warns about a place binding only where there is no solid to place', () => {
  const classes = new Map([
    ['Kitchen.Cup', { class: 'Kitchen.Cup', name: 'Cup', inputs: [{ name: 'height', type: 'Length' }], outputs: [{ name: 'solid', type: 'Solid' }] }],
    ['Geometry.Planes.StandardPlane', { class: 'Geometry.Planes.StandardPlane', name: 'StandardPlane', inputs: [{ name: 'orientation', type: 'String' }], outputs: [{ name: 'plane', type: 'Plane' }] }],
  ]);
  const text = ['MT A {', '  algorithm {', '    module Kitchen.Cup cup;', '    cup.placeDx = 100 mm;', '    cup.placeAngle = 90 deg;',
    '    module Geometry.Planes.StandardPlane flat;', '    flat.orientation = "XY";', '    flat.placeDy = 5 mm;', '  }', '}'].join('\n');
  const messages = localDiagnostics(text, indexSource(text), classes).map(item => item.message);
  assert.ok(!messages.some(message => /cup|Cup/.test(message)), messages.join('; '));
  assert.ok(messages.some(message => /flat\.placeDy: placeDy places a part's solids, and StandardPlane has no Solid/.test(message)), messages.join('; '));
  assert.equal(placeableRow({ outputs: [{ name: 'parts', type: 'List<Solid>' }] }), true);
  assert.equal(placeableRow({ outputs: [{ name: 'point', type: 'Point' }] }), false);
});

test('a drop is written by the engine for mates, explodes and a free part it places by its bindings; else Move/Copy opens', () => {
  assert.equal(dropWritesPlace({ kind: 'mates' }), true);
  assert.equal(dropWritesPlace({ kind: 'explode' }), true);
  assert.equal(dropWritesPlace({ kind: 'free', place: true }), true);
  assert.equal(dropWritesPlace({ kind: 'free', place: false }), false);
  assert.equal(dropWritesPlace({ kind: 'free' }), false);
  assert.equal(dropWritesPlace(null), false);
});
