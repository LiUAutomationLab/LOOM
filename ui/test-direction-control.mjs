import assert from 'node:assert/strict';
import test from 'node:test';
import { directionSpec, directionChoices, currentDirection, applyDirection, directionRowRole, sketchOfCurve } from './src/directionControl.js';

// Extrude surface's inputs, as describe_module lists them
const extrude = [
  { name: 'curve', type: 'Curve' }, { name: 'dx', type: 'Real', default: '1' }, { name: 'dy', type: 'Real', default: '0' }, { name: 'dz', type: 'Real', default: '0' },
  { name: 'length', type: 'Length' }, { name: 'directionFrom', type: 'String', default: '"xyz"', domain: { options: ['xyz', 'plane normal', 'line or edge'] } },
  { name: 'plane', type: 'Plane' }, { name: 'axis', type: 'Line' }, { name: 'axisSolid', type: 'Solid' }, { name: 'axisAt', type: 'List<Point>' }, { name: 'reverse', type: 'Boolean', default: 'false' },
];
const spec = directionSpec(extrude);

test('a tool with dx dy dz gets the row; one whose numbers default to 0 0 0 (Thicken: along the normal) does not', () => {
  assert.deepEqual(spec.fields, ['dx', 'dy', 'dz']);
  assert.equal(spec.from, 'directionFrom');
  assert.equal(directionSpec([{ name: 'dx', type: 'Real', default: '0' }, { name: 'dy', type: 'Real', default: '0' }, { name: 'dz', type: 'Real', default: '0' }]), null);
  assert.equal(directionSpec([{ name: 'dx', type: 'Length' }, { name: 'dy', type: 'Length' }, { name: 'dz', type: 'Length' }]), null);   // a move: distances, not a direction
});

test('the numbers read as a named direction, Reverse included', () => {
  assert.equal(currentDirection(spec, {}), '+x');                                   // the defaults
  assert.equal(currentDirection(spec, { dx: '0', dy: '1', dz: '0' }), '+y');
  assert.equal(currentDirection(spec, { dx: '0', dy: '2', dz: '0', reverse: 'true' }), '-y');
  assert.equal(currentDirection(spec, { dx: '1', dy: '1', dz: '0' }), 'custom');
  assert.equal(currentDirection(spec, { dx: 'inputs.d', dy: '0', dz: '0' }), 'custom');
});

test('Normal to sketch is offered for a sketch curve and binds that sketch plane', () => {
  assert.equal(sketchOfCurve('sketch1.path'), 'sketch1');
  assert.equal(sketchOfCurve('[p1.point]'), null);
  const values = { curve: 'sketch1.path' };
  assert.ok(directionChoices(spec, values).some(choice => choice.key === 'sketch'));
  assert.ok(!directionChoices(spec, { curve: 'line1.line.curve' }).some(choice => choice.key === 'sketch'));
  const patch = applyDirection(spec, 'sketch', values);
  assert.deepEqual(patch, { directionFrom: '"plane normal"', plane: 'sketch1.plane' });
  assert.equal(currentDirection(spec, { ...values, ...patch }), 'sketch');
  assert.equal(currentDirection(spec, { ...values, directionFrom: '"plane normal"', plane: 'datum1.plane' }), 'plane');
});

test('an axis choice writes the numbers and clears Reverse; custom keeps them', () => {
  assert.deepEqual(applyDirection(spec, '-z', { reverse: 'true' }), { directionFrom: '"xyz"', reverse: 'false', dx: '0', dy: '0', dz: '-1' });
  assert.deepEqual(applyDirection(spec, 'custom', { dx: '3' }), { directionFrom: '"xyz"' });
  assert.deepEqual(applyDirection(spec, 'line', {}), { directionFrom: '"line or edge"' });
});

test('the inputs a choice needs come up as steps; the rest wait under More', () => {
  assert.equal(directionRowRole(spec, '+y', 'directionFrom'), 'hidden');
  assert.equal(directionRowRole(spec, '+y', 'dx'), 'more');
  assert.equal(directionRowRole(spec, 'custom', 'dx'), 'step');
  assert.equal(directionRowRole(spec, 'plane', 'plane'), 'step');
  assert.equal(directionRowRole(spec, 'sketch', 'plane'), 'more');
  assert.equal(directionRowRole(spec, 'line', 'axisAt'), 'step');
  assert.equal(directionRowRole(spec, 'line', 'axis'), 'more');
  assert.equal(directionRowRole(spec, '+y', 'length'), null);
});

test('a tool that already names its direction keeps its own list; Custom names the fields the tool has', () => {
  const cylinderAt = [{ name: 'direction', type: 'String', default: '"Z"', domain: { options: ['Z', 'X', 'Y', 'vector', 'face'] } },
    { name: 'dx', type: 'Real', default: '0' }, { name: 'dy', type: 'Real', default: '0' }, { name: 'dz', type: 'Real', default: '1' }];
  assert.equal(directionSpec(cylinderAt), null);
  const mirror = [{ name: 'solid', type: 'Solid' }, { name: 'nx', type: 'Real', default: '0' }, { name: 'ny', type: 'Real', default: '1' }, { name: 'nz', type: 'Real', default: '0' }, { name: 'plane', type: 'Plane' }];
  assert.equal(directionSpec(mirror), null);   // its plane wins over the numbers
  const torus = [{ name: 'nx', type: 'Real', default: '0' }, { name: 'ny', type: 'Real', default: '0' }, { name: 'nz', type: 'Real', default: '1' },
    { name: 'directionFrom', type: 'String', default: '"xyz"', domain: { options: ['xyz', 'plane normal', 'line or edge'] } },
    { name: 'plane', type: 'Plane' }, { name: 'axis', type: 'Line' }, { name: 'axisSolid', type: 'Solid' }, { name: 'axisAt', type: 'List<Point>' }, { name: 'reverse', type: 'Boolean', default: 'false' }];
  const own = directionSpec(torus);
  assert.equal(currentDirection(own, {}), '+z');
  const labels = directionChoices(own, {}).map(choice => choice.label);
  assert.ok(labels.includes('Custom (nx, ny, nz)'));
  assert.ok(labels.includes('Along an edge or line') && !labels.includes('Normal to sketch'));   // no sketch curve to be square to
});
