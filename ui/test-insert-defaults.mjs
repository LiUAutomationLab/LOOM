import test from 'node:test';
import assert from 'node:assert/strict';
import { browseTitle, defaultBindings, fileAcceptFor, isQuietDefault, literalDefault } from './src/moduleCommands.js';

// Inserting a feature writes the defaults of the numbers you would tune, so the MT and the Inspector show them; a choice left at its default and an optional amount left at zero are not written.
const extrude = { parameters: [
  { name: 'profile', type: 'ClosedProfile', default: null, required: true },
  { name: 'plane', type: 'Plane', default: null, required: true },
  { name: 'distance', type: 'Length', default: '1 m' },
] };
const fillet = { parameters: [
  { name: 'solid', type: 'Solid', default: null, required: true },
  { name: 'radius', type: 'Length', default: '0.005 m' },
  { name: 'selector', type: 'String', default: '"all"' },
  { name: 'at', type: 'List<Point>', default: '[]' },
] };

test('an empty input with a plain default is written', () => {
  assert.deepEqual(defaultBindings(extrude, { profile: 'sk.profile', plane: 'sk.plane' }), { distance: '1 m' });
  assert.deepEqual(defaultBindings(fillet, { solid: 'box1.solid' }), { radius: '0.005 m' });   // selector "all" is a choice at its default: left out
});

test('choices at their default, zero amounts and flags are quiet and are not written', () => {
  const wizard = { parameters: [
    { name: 'size', type: 'String', default: '"M6"' }, { name: 'kind', type: 'String', default: '"simple"' }, { name: 'plated', type: 'String', default: '"no"' },
    { name: 'slotLength', type: 'Length', default: '0 m' }, { name: 'slotAngle', type: 'Angle', default: '0 deg' }, { name: 'depth', type: 'Length', default: '0 m' },
    { name: 'diameter', type: 'Length', default: '0 m' }, { name: 'count', type: 'Integer', default: '3' }, { name: 'tilt', type: 'Angle', default: '15 deg' }, { name: 'mirror', type: 'Boolean', default: 'false' },
  ] };
  assert.deepEqual(defaultBindings(wizard, {}), { count: '3', tilt: '15 deg' });
  assert.equal(isQuietDefault({ type: 'String', default: '"simple"' }), true);
  assert.equal(isQuietDefault({ type: 'Length', default: '0.0 mm' }), true);
  assert.equal(isQuietDefault({ type: 'Length', default: '0.005 m' }), false);
  assert.equal(isQuietDefault({ type: 'Plane', default: 'Origin.XY' }), false);
});

test('a typed value wins, and lists and references are never defaulted', () => {
  assert.deepEqual(defaultBindings(extrude, { distance: '20 mm' }), {});
  assert.equal(literalDefault({ type: 'List<Point>', default: '[]' }), null);
  assert.equal(literalDefault({ type: 'Plane', default: 'Origin.XY' }), null);
  assert.equal(literalDefault({ type: 'Integer', default: '3' }), '3');
  assert.equal(literalDefault({ type: 'Boolean', default: 'true' }), 'true');
  assert.equal(literalDefault({ type: 'Angle', default: '90 deg' }), '90 deg');
});

test('inputs that name a library file get a Browse button with the file types their class reads (audit 2026-11-21, fix 4)', () => {
  assert.equal(fileAcceptFor('Geometry.Import.ImportStep', 'path'), '.step,.stp');
  assert.equal(fileAcceptFor('Geometry.SheetMetal.SheetFromDxf', 'path'), '.dxf,.dwg');
  assert.equal(fileAcceptFor('Geometry.Surfaces.InsertMesh', 'path'), '.stl,.obj,.gltf,.glb,.ply,.3mf');
  assert.equal(fileAcceptFor('Geometry.Curves.FitMeshFileSection', 'file'), '.stl');
  assert.match(fileAcceptFor('Geometry.Import.PcbFromGerber', 'drills'), /\.drl/);
  assert.equal(fileAcceptFor('Geometry.Import.ImportStep', 'unit'), null);
  assert.equal(fileAcceptFor('Geometry.Solids.Box', 'path'), null);
});

test('Browse says where the file is kept: the project folder, or User Library/Reference files for a shipped model', () => {
  assert.match(browseTitle('User Library/Bracket/Bracket.mt', '.step,.stp'), /\.step \.stp file: it is kept in this model's project folder/);
  assert.match(browseTitle('Standard Library/Geometry/Box.mt', '.dxf'), /shipped and read-only.*User Library\/Reference files/);
  assert.equal(browseTitle('', '.dxf'), 'Open a model first');
});
