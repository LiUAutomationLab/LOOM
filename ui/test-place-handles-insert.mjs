// 2026-12-09, follow-up to the place handles (AS-014): the Insert panel's Component placement box gets the place rows' handles (the ring round
// the vertical axis for the angle, an arrow along X, Y or Z for an offset), dragged live into the box with the same snapping; the Edit panel's
// placeDx/Dy/Dz rows get the arrows too; and the Browser's Place... opens the Edit panel on its Place rows (a PlaceSolid on its angle), the typed
// box staying for a part with no panel to open.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { PLACE_KEY_TO_PORT, placeArrowAnchor, placeDefault, placeEditTarget, placementPorts, placeTransform, withPlaceRows } from './src/placeBindings.js';
import { PLACE_ANGLE_HANDLE, PLACE_MOVE_HANDLES, lengthMetres, valueHandleFor } from './src/moduleCommands.js';
import { snapDegrees } from './src/arcHandle.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');
const mm = text => lengthMetres(text, [], 'mm');

test('the shift rows have arrows along the world axes; the angle keeps its ring', () => {
  assert.deepEqual(Object.keys(PLACE_MOVE_HANDLES), ['placeDx', 'placeDy', 'placeDz']);
  assert.deepEqual(valueHandleFor('Kitchen.Cup', 'placeDx'), { field: 'placeDx', anchor: 'place', along: 'fixed', direction: [1, 0, 0], activeOnly: true });
  assert.deepEqual(valueHandleFor('Geometry.Solids.Box', 'placeDy').direction, [0, 1, 0]);
  assert.deepEqual(valueHandleFor('', 'placeDz').direction, [0, 0, 1], 'any class, the Insert box too');
  assert.equal(valueHandleFor('', 'placeAngle'), PLACE_ANGLE_HANDLE);
  assert.equal(valueHandleFor('Geometry.Operations.LinearPattern', 'dx').anchor, 'model', 'a class\'s own dx is untouched');
  assert.equal(valueHandleFor('Kitchen.Cup', 'toString'), null, 'only the place ports');
  assert.throws(() => { PLACE_MOVE_HANDLES.placeDx.direction = [0, 1, 0]; }, TypeError);
});

test('an arrow starts at the part\'s origin with its own value at 0, so the ring at the tip is where the part is', () => {
  const values = { placeDx: '100 mm', placeDy: '20 mm', placeDz: '' };
  assert.deepEqual(placeArrowAnchor('placeDx', values, mm), [0, 0.02, 0]);
  assert.deepEqual(placeArrowAnchor('placeDy', values, mm), [0.1, 0, 0]);
  assert.deepEqual(placeArrowAnchor('placeDz', values, mm), [0.1, 0.02, 0]);
  assert.equal(placeArrowAnchor('placeDy', { placeDx: 'width / 2' }, mm), null, 'an expression: no arrow, the row is typed');
  assert.equal(placeArrowAnchor('placeAngle', values, mm), null);
  assert.equal(placeDefault('placeDx'), '0 mm');
  assert.equal(placeDefault('placeAngle'), '0 deg');
  assert.equal(placeDefault('height'), '');
});

test('the Insert box is read and written through the port names', () => {
  assert.deepEqual(PLACE_KEY_TO_PORT, { dx: 'placeDx', dy: 'placeDy', dz: 'placeDz', angle: 'placeAngle' });
  const box = { dx: '20 mm', angle: '90' };
  assert.deepEqual(placementPorts(box), { placeDx: '20 mm', placeDy: '', placeDz: '', placeAngle: '90' });
  // a drag of the ring: the handle writes its field (placeAngle) on the ports, and the box gets angle back, the rest as it was
  const dragged = { ...box, ...placeTransform({ ...placementPorts(box), placeAngle: `${Math.round(snapDegrees(93))} deg` }) };
  assert.deepEqual(dragged, { dx: '20 mm', angle: '95 deg' });
  assert.equal(Math.round(snapDegrees(93.4, 5, true)), 93, 'Alt: single degrees');
});

test('the Browser\'s Place... opens the Edit panel on the Place rows (a PlaceSolid on its angle)', () => {
  const cup = { name: 'cup', class: 'Kitchen.Cup', bindings: {} };
  assert.deepEqual(placeEditTarget(cup), { ...cup, openGroup: 'place', openRow: 'placeAngle' });
  assert.deepEqual(placeEditTarget({ name: 'cup_place_solid', class: 'Geometry.Operations.PlaceSolid' }).openRow, 'angle');
  assert.equal(placeEditTarget({ name: 'cup_place_solid', class: 'Geometry.Operations.PlaceSolid' }).openGroup, undefined);
  const plain = { class: 'Kitchen.Pot', parameters: [], outputs: [{ name: 'solid', type: 'Solid' }] };
  assert.equal(withPlaceRows(plain, {}), plain, 'a part not placed and not a component: no rows ...');
  assert.equal(withPlaceRows(plain, { wanted: true }).parameters.length, 4, '... unless Place... asked for them');
  assert.equal(withPlaceRows(plain, { inserting: true, wanted: true }), plain);
});

test('the panels are wired', () => {
  const form = source('ModuleForm.jsx');
  assert.match(form, /const placeField = inserting && info\?\.component && placeFocus \? PLACE_KEY_TO_PORT\[placeFocus\]/);
  assert.match(form, /const sizeHandle = placeField \? valueHandleFor\(module\.class, placeField\) : valueHandleFor\(module\.class, active\);/);
  assert.match(form, /const writeHandle = placeField \? change => setPlacement\(old => \(\{ \.\.\.old, \.\.\.placeTransform\(change\(placementPorts\(old\)\)\) \}\)\) : setValues;/);
  assert.match(form, /const onDrag = event => writeHandle\(previous => \(\{ \.\.\.previous, \[sizeHandle\.field\]:/);
  assert.match(form, /sizeHandle\?\.anchor === 'place' \? placeArrowAnchor\(sizeHandle\.field, handleValues,/);
  assert.match(form, /onFocus=\{\(\) => \{ setActive\(''\); setPlaceOnFace\(false\); setPlaceFocus\(key\); \}\}/, 'opening a box shows its handle');
  assert.match(form, /useEffect\(\(\) => \{ if \(active\) setPlaceFocus\(''\); \}, \[active\]\);/, 'a row opened takes the handle back');
  assert.match(form, /useState\(module\.openRow \|\| ''\)/);
  assert.match(form, /useState\(\(\) => \(module\.openGroup \? \{ \[module\.openGroup\]: true \} : \{\}\)\)/);
  assert.match(form, /wanted: module\.openGroup === 'place'/);
  const tree = source('BrowserTree.jsx');
  assert.match(tree, /if \(target\) \{ setEditing\(placeEditTarget\(target\)\); return; \}/);
  assert.match(tree, /moduleTools\.run\('component\.place'/, 'the typed box stays as the fallback');
  assert.match(source('ThreeWireframe.jsx'), /if \(detail\.direction\) \{/, 'an arrow along a direction is the view\'s normal handle');
});
