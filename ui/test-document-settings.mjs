// Document settings: the file's views and units, the Browser's Reference grouping, and the Design Properties edits.
import assert from 'node:assert/strict';
import test from 'node:test';
import { deleteView, onViewsChanged, readViews, registerFileViews, saveView } from './src/namedViews.js';
import { PROPERTY_FIELDS, UNIT_CHOICES, changedProperties, displayFor } from './src/documentSettings.js';
import { isReference } from './src/moduleCommands.js';

const memory = () => { const rows = new Map(); return { getItem: key => rows.get(key) ?? null, setItem: (key, value) => rows.set(key, value) }; };

test('a view saved while a file is open goes to the file, in model coordinates', () => {
  const storage = memory(), saved = [], removed = [];
  registerFileViews('User Library/A/A.mt', [], { save: view => saved.push(view), remove: name => removed.push(name) });
  saveView('User Library/A/A.mt', 'Iso', { position: [1, 2, 3], target: [0, 0, 0] }, storage);   // scene (x, y, z) is model (x, -z, y)
  assert.deepEqual(saved, [{ name: 'Iso', position: [1, -3, 2], target: [0, -0, 0] }]);
  assert.deepEqual(storage.getItem('mt-studio.views.v1:User Library/A/A.mt'), null, 'nothing is written to browser storage');
  // the file's views come back in scene coordinates, marked, and the file wins over a browser view of the same name
  storage.setItem('mt-studio.views.v1:User Library/A/A.mt', JSON.stringify([{ name: 'Iso', position: [9, 9, 9], target: [0, 0, 0] }, { name: 'Old', position: [1, 1, 1], target: [0, 0, 0] }]));
  registerFileViews('User Library/A/A.mt', [{ name: 'Iso', position: [1, -3, 2], target: [0, 0, 0] }], { save: () => {}, remove: name => removed.push(name) });
  const views = readViews('User Library/A/A.mt', storage);
  assert.deepEqual(views.map(row => [row.name, row.inFile === true]), [['Iso', true], ['Old', false]]);
  assert.deepEqual(views[0].position, [1, 2, 3]);
  deleteView('User Library/A/A.mt', 'Iso', storage);
  assert.deepEqual(removed, ['Iso']);
  deleteView('User Library/A/A.mt', 'Old', storage);
  assert.deepEqual(readViews('User Library/A/A.mt', storage).map(row => row.name), ['Iso'], 'a browser-only view is deleted from browser storage');
  registerFileViews(null);
});

test('without a file, views stay in browser storage as before', () => {
  const storage = memory();
  registerFileViews(null);
  saveView('P', 'Home', { position: [1, 1, 1], target: [0, 0, 0] }, storage);
  assert.deepEqual(readViews('P', storage).map(row => row.name), ['Home']);
});

test('changing the file notifies the views menu', () => {
  let calls = 0;
  const off = onViewsChanged(() => { calls += 1; });
  registerFileViews('X', [], {});
  registerFileViews(null);
  off();
  registerFileViews('X', [], {});
  registerFileViews(null);
  assert.equal(calls, 2);
});

test("the file's units and decimals win over the Preferences", () => {
  const settings = { 'design.units': 'mm', 'design.lengthDecimals': 2 };
  // dual and fractions: Preferences > Design only (audit PF-062), none unless chosen
  assert.deepEqual(displayFor({ units: 'in', precision: 3 }, settings), { units: 'in', decimals: 3, angles: 'deg', mass: 'kg', dual: '', fractions: 0 });
  assert.deepEqual(displayFor({ units: null, precision: null }, settings), { units: 'mm', decimals: 2, angles: 'deg', mass: 'kg', dual: '', fractions: 0 });
  assert.deepEqual(displayFor({ units: 'yards', precision: 0 }, settings), { units: 'mm', decimals: 0, angles: 'deg', mass: 'kg', dual: '', fractions: 0 }, 'an unknown unit is ignored; zero decimals is a real value');
  assert.deepEqual(UNIT_CHOICES, ['mm', 'cm', 'm', 'in', 'ft']);
});

test('only points you typed in, planes and the origin axes are Reference; the rest is Features', () => {
  const module = (name, cls) => ({ name, class: cls });
  assert.equal(isReference(module('origin', 'Geometry.Points.PointXYZ')), true);
  assert.equal(isReference(module('plane_xy', 'Geometry.Planes.StandardPlane')), true);
  assert.equal(isReference(module('up', 'Geometry.Planes.OffsetPlane')), true);
  assert.equal(isReference(module('z_axis', 'Geometry.Curves.TwoPointLine')), true);
  assert.equal(isReference(module('z_axis_end', 'Geometry.Points.PointXYZ')), true);
  assert.equal(isReference(module('rod', 'Geometry.Curves.TwoPointLine')), false, 'a line you drew is a feature');
  assert.equal(isReference(module('holes', 'Geometry.Points.RectangularGrid')), false);
  assert.equal(isReference(module('post', 'Geometry.Solids.Cylinder')), false);
  assert.equal(isReference({ name: 'x' }), false);
});

test('Design Properties sends only what changed, and empty text removes a value', () => {
  assert.deepEqual(PROPERTY_FIELDS.map(([key]) => key), ['project', 'part_number', 'revision', 'author', 'organization', 'description', 'license']);
  assert.deepEqual(changedProperties({ author: 'Jane', revision: 'A' }, { author: 'Jane', revision: 'B', part_number: ' X1 ' }), { part_number: 'X1', revision: 'B' });
  assert.deepEqual(changedProperties({ author: 'Jane' }, { author: '' }), { author: '' });
  assert.deepEqual(changedProperties({}, {}), {});
});

// The camera: scene pose -> model coordinates -> the six-significant-digit text the server writes -> back to a scene pose.
import { toModel, toScene } from './src/namedViews.js';
const fileText = value => (Math.abs(value) >= 1e-9 ? Number(value.toPrecision(6)) : 0);   // what studio_document.py writes and reads
const roundTrip = pose => ({ position: toScene(toModel(pose.position).map(fileText)), target: toScene(toModel(pose.target).map(fileText)) });

test('a saved camera comes back where it was, to six significant digits', () => {
  const poses = [
    { position: [0.12, 7.347880794884118e-18, 7.347880794884118e-18], target: [0, 0, 0] },              // the Right view read from the app
    { position: [0.06999999999999998, 0.04500000000000002, 0.0825], target: [0, 0, 0] },                // the default isometric camera read from the app
    { position: [123.456789, -45.678901, 7.8901234], target: [1.5, -2.25, 0.125] },
    { position: [0.0001234567, 0.5, -0.25], target: [0, 0.001, 0] },
  ];
  for (const pose of poses) {
    const back = roundTrip(pose);
    for (const key of ['position', 'target']) {
      pose[key].forEach((value, index) => {
        const scale = Math.max(...pose.position.map(Math.abs), 1e-12);
        assert.ok(Math.abs(back[key][index] - value) <= 5e-6 * Math.max(Math.abs(value), 0) + 1e-9, `${key}[${index}]: ${value} came back as ${back[key][index]}`);
        assert.ok(Math.abs(back[key][index] - value) / scale < 1e-5);
      });
    }
  }
  assert.deepEqual(toScene(toModel([1, 2, 3])), [1, 2, 3]);
  assert.deepEqual(toModel([1, 2, 3]), [1, -3, 2]);
});
