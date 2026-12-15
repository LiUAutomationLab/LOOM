// AS-014 follow-up (2026-12-09): a part placed by its own bindings (placeDx, placeDy, placeDz, placeAngle) shows them on its Edit panel as
// optional rows under Place, and placeAngle gets Place's rotate handle (TG-109): a dashed arc about the vertical axis through the origin (the
// bindings' hinge, mtstudio/language/mt_place.py), the ring at the angle, a drag in steps of 5 degrees (Alt: single degrees). Typing still works.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { PLACE_ROWS, withPlaceRows } from './src/placeBindings.js';
import { ORIGIN_HINGE, arcCentre, arcDegrees, fixedHinge, hingeAxis, snapDegrees } from './src/arcHandle.js';
import { PLACE_ANGLE_HANDLE, valueHandleFor } from './src/moduleCommands.js';
import { groupOn, groupValues, groupsFor } from './src/panelGroups.js';
import { toolLabelFor, toolPromptFor } from './src/toolPrompts.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const cup = { class: 'Kitchen.Cup', component: true, parameters: [{ name: 'height', type: 'Length', default: '80 mm', required: false }], outputs: [{ name: 'solid', type: 'Solid' }] };
const names = info => info.parameters.map(row => row.name);

test('a part\'s panel shows the place rows: a component, or a module already placed by them; never while inserting', () => {
  assert.deepEqual(names(withPlaceRows(cup, {})), ['height', 'placeDx', 'placeDy', 'placeDz', 'placeAngle']);
  assert.deepEqual(withPlaceRows(cup, {}).parameters.at(-1), { name: 'placeAngle', type: 'Angle', default: '0 deg', required: false, place: true });
  const box = { ...cup, class: 'Geometry.Solids.Box', component: false };
  assert.equal(withPlaceRows(box, {}), box, 'a plain feature that makes a solid is not cluttered with them');
  assert.deepEqual(names(withPlaceRows(box, { bindings: { placeAngle: '90 deg' } })).slice(1), PLACE_ROWS.map(row => row.name), 'but shows them once it is placed by them');
  assert.equal(withPlaceRows(cup, { inserting: true }), cup, 'Insert has its Component placement box');
  const plane = { ...cup, outputs: [{ name: 'plane', type: 'Plane' }] };
  assert.equal(withPlaceRows(plane, { bindings: { placeDx: '5 mm' } }), plane, 'nothing to place: no rows');
  const own = { ...cup, parameters: [{ name: 'placeAngle', type: 'Real', default: '1', required: false }] };
  assert.deepEqual(withPlaceRows(own, {}).parameters.filter(row => row.name === 'placeAngle'), own.parameters, 'a port the class declares stays its own');
  assert.equal(withPlaceRows(null, {}), null);
  assert.deepEqual(names(withPlaceRows({ ...cup, outputs: [{ name: 'parts', type: 'List<Solid>' }] }, {})).length, 5);
});

test('the place rows sit in an optional Place group, ticked when one is written', () => {
  const rows = withPlaceRows(cup, {}).parameters;
  const [group] = groupsFor('Kitchen.Cup', rows).filter(item => item.id === 'place');
  assert.equal(group.title, 'Place');
  assert.equal(group.optional, true);
  assert.deepEqual(group.rows.map(row => row.name), ['placeDx', 'placeDy', 'placeDz', 'placeAngle']);
  assert.equal(groupOn(group, { placeAngle: '90 deg' }), true);
  assert.equal(groupOn(group, {}), false);
  assert.deepEqual(groupValues(group, false), { placeDx: '', placeDy: '', placeDz: '', placeAngle: '' }, 'unticked: the lines go from the file');
  assert.equal(toolLabelFor('Kitchen.Cup', 'placeAngle'), 'Place angle');
  assert.match(toolPromptFor('Kitchen.Cup', 'placeAngle'), /vertical axis through the origin[\s\S]*drag the ring round the arc/);
  assert.match(toolPromptFor('Geometry.Operations.PlaceSolids', 'angle'), /about the hinge/, 'a class\'s own hint still wins');
});

test('placeAngle has Place\'s rotate handle, about the vertical axis through the origin, on any class', () => {
  for (const cls of ['Kitchen.Cup', 'Geometry.Solids.Box', 'Geometry.Solids.Extrude', 'Geometry.Solids.Sweep']) assert.equal(valueHandleFor(cls, 'placeAngle'), PLACE_ANGLE_HANDLE, cls);
  assert.deepEqual({ ...PLACE_ANGLE_HANDLE }, { field: 'placeAngle', anchor: 'hinge', hinge: 'origin', unit: 'deg', min: -360, max: 360, activeOnly: true });
  assert.equal(valueHandleFor('Kitchen.Cup', 'placeDx').along, 'fixed', 'the shift rows have arrows too (test-place-handles-insert.mjs)');
  assert.equal(valueHandleFor('Kitchen.Cup', ''), null);
  assert.equal(valueHandleFor('Geometry.Operations.PlaceSolid', 'angle').hinge, undefined, 'PlaceSolid reads its hinge from the build and the clicks');
  assert.deepEqual(fixedHinge(PLACE_ANGLE_HANDLE), [[0, 0, 0], [0, 0, 1]]);
  assert.equal(fixedHinge(valueHandleFor('Geometry.Operations.PlaceSolid', 'angle')), null);
  fixedHinge(PLACE_ANGLE_HANDLE)[0][0] = 9;
  assert.deepEqual(ORIGIN_HINGE, [[0, 0, 0], [0, 0, 1]], 'a copy: the constant is not changed by a reader');
  // the arc is centred on the vertical axis at the height of the model's middle; turning is right-handed about +Z
  assert.deepEqual(arcCentre(ORIGIN_HINGE, [0.1, 0.05, 0.02]), [0, 0, 0.02]);
  assert.deepEqual(hingeAxis(ORIGIN_HINGE), [0, 0, 1]);
  assert.equal(Math.round(arcDegrees([100, 100], [150, 100], [100, 50], 1)), 90, 'seen from above, anticlockwise is +90 about Z');
  assert.equal(snapDegrees(87), 85);
  assert.equal(snapDegrees(88), 90);
  assert.equal(snapDegrees(87.26, 5, true), 87.3, 'Alt frees it');
});

test('the panels are wired: Edit and the Inspector add the place rows, the handle takes the fixed hinge and writes the row it names', () => {
  const form = source('ModuleForm.jsx');
  assert.match(form, /setInfo\(withPlaceRows\(withMateTarget\(module\.class, withExtraChoices\(module\.class, result\)\), \{ inserting, bindings: module\.bindings, wanted: module\.openGroup === 'place' \}\)\)/);
  assert.match(form, /const fixed = fixedHinge\(sizeHandle\), clicked = fixed \? null : lastPick\(values\.axisAt\);/);
  assert.match(form, /const hinge = fixed \|\| hingeFrom\(/);
  assert.match(form, /\[sizeHandle\.field\]: event\.detail\.text !== undefined/, 'a drag writes the handle\'s own field: placeAngle');
  assert.match(form, /`\$\{Math\.round\(event\.detail\.degrees\)\} deg`/);
  assert.match(source('FeatureValues.jsx'), /setInfo\(withPlaceRows\(result, \{ bindings: module\.bindings \}\)\)/);
  assert.match(source('ThreeWireframe.jsx'), /handle\.unit === 'deg' && handle\.arc\) \{/);
});
