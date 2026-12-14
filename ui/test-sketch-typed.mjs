import assert from 'node:assert/strict';
import test from 'node:test';
import { liveReadout, opensTyped, stepFor, stepText, typedFields, typedPoint } from './src/sketch/sketchTyped.js';

const near = (a, b) => Math.abs(a - b) < 1e-9;
const at = p => ({ at: p });

test('every drawing tool says what can be typed at each stage', () => {
  assert.deepEqual(typedFields('line', {}, { start: at([0, 0]) }).map(f => f.label), ['Length', 'Angle']);
  assert.deepEqual(typedFields('axis', {}, { start: at([0, 0]) }).map(f => f.label), ['Length', 'Angle']);
  assert.deepEqual(typedFields('rect', {}, { corner: [0, 0] }).map(f => f.label), ['Width', 'Height']);
  assert.deepEqual(typedFields('circle', {}, { center: at([0, 0]) }).map(f => f.label), ['Radius']);
  assert.deepEqual(typedFields('polygon', {}, { center: at([0, 0]) }).map(f => f.label), ['Radius']);
  assert.deepEqual(typedFields('slot', {}, { first: at([0, 0]) }).map(f => f.label), ['Length']);
  assert.deepEqual(typedFields('slot', {}, { first: at([0, 0]), second: at([1, 0]) }).map(f => f.label), ['Width']);
  assert.deepEqual(typedFields('ellipse', {}, { center: at([0, 0]) }).map(f => f.label), ['Major radius']);
  assert.deepEqual(typedFields('ellipse', {}, { center: at([0, 0]), major: [1, 0] }).map(f => f.label), ['Minor radius']);
  assert.deepEqual(typedFields('point', {}, null).map(f => f.label), ['X', 'Y']);
  assert.equal(typedFields('line', {}, null), null);                                    // nothing to size before the start
  assert.equal(typedFields('select', {}, null), null);
  assert.equal(typedFields('trim', {}, null), null);
});

test('a typed size puts the next point the right distance away, in the direction of the pointer', () => {
  const polygon = typedPoint('polygon', { center: at([0, 0]) }, [0.02], [0.5, 0.5]);       // pointer up and to the right
  assert.ok(near(Math.hypot(...polygon), 0.02) && polygon[0] > 0 && polygon[1] > 0 && near(polygon[0], polygon[1]));
  const slot = typedPoint('slot', { first: at([0.01, 0.01]) }, [0.05], [0.5, 0.01]);         // along +x
  assert.ok(near(slot[0], 0.06) && near(slot[1], 0.01));
  const ellipse = typedPoint('ellipse', { center: at([0, 0]) }, [0.03], [-1, 0]);
  assert.ok(near(ellipse[0], -0.03) && near(ellipse[1], 0));
  assert.deepEqual(typedPoint('point', null, [0.012, -0.004], [9, 9]), [0.012, -0.004]);
  assert.equal(typedPoint('point', null, [0.012, NaN], [0, 0]), null);
  assert.equal(typedPoint('line', { start: at([0, 0]) }, [0.05], [1, 0]), null);               // the older path keeps these
});

test('a typed width is half either side of the slot axis, on the side the pointer is on', () => {
  const draft = { first: at([0, 0]), second: at([0.1, 0]) };
  const up = typedPoint('slot', draft, [0.02], [0.05, 0.03]), down = typedPoint('slot', draft, [0.02], [0.05, -0.03]);
  assert.ok(near(up[0], 0.05) && near(up[1], 0.01));                                         // half of 20 mm, above
  assert.ok(near(down[0], 0.05) && near(down[1], -0.01));                                    // and below
  const minor = typedPoint('ellipse', { center: at([0, 0]), major: [0.1, 0] }, [0.015], [0.03, -0.05]);
  assert.ok(near(minor[0], 0) && near(minor[1], -0.015));
});

test('the live readout says what typing would set', () => {
  assert.equal(liveReadout('line', {}, { start: at([0, 0]) }, [0.03, 0.04]), '50 mm  ∠ 53.1°');
  assert.equal(liveReadout('line', {}, { start: at([0, 0]) }, [0, 0]), null);
  assert.equal(liveReadout('rect', {}, { corner: [0, 0] }, [0.06, -0.03]), '60 mm × 30 mm');
  assert.equal(liveReadout('rect', { rect: 'centre' }, { corner: [0, 0] }, [0.03, 0.01]), '60 mm × 20 mm');
  assert.equal(liveReadout('circle', {}, { center: at([0, 0]) }, [0.012, 0]), 'R 12 mm');
  assert.equal(liveReadout('polygon', {}, { center: at([0, 0]) }, [0, 0.02]), 'R 20 mm');
  assert.equal(liveReadout('slot', {}, { first: at([0, 0]) }, [0.04, 0]), 'L 40 mm');
  assert.equal(liveReadout('slot', {}, { first: at([0, 0]), second: at([0.1, 0]) }, [0.05, 0.007]), 'W 14 mm');
  assert.equal(liveReadout('ellipse', {}, { center: at([0, 0]) }, [0.03, 0]), 'a 30 mm');
  assert.equal(liveReadout('ellipse', {}, { center: at([0, 0]), major: [0.1, 0] }, [0.02, 0.011]), 'b 11 mm');
  assert.equal(liveReadout('select', {}, null, [0, 0]), null);
  assert.equal(liveReadout('line', {}, { start: at([0, 0]) }, null), null);
});

test('a number steps up and down, keeping its unit; anything else stays as typed', () => {
  assert.equal(stepText('45 mm', 1), '46 mm');
  assert.equal(stepText('45mm', -1), '44 mm');
  assert.equal(stepText('30', 1), '31');
  assert.equal(stepText('12.5 mm', -1, 0.1), '12.4 mm');
  assert.equal(stepText('0.3', 1, 0.1), '0.4');                                          // no float tails
  assert.equal(stepText('2 mm', -1, 10), '-8 mm');
  assert.equal(stepText('inputs.height', 1), 'inputs.height');
  assert.equal(stepText('height = 120 mm', 1), 'height = 121 mm');                       // a new parameter steps its value
  assert.equal(stepText('2 * 3', 1), '2 * 3');
  assert.equal(stepText('', 1), '1'); assert.equal(stepText('  ', -1, 10), '-10');        // an empty box (a step button on an empty X) steps from 0
  assert.equal(stepText('.5', 1), '1.5'); assert.equal(stepText('-.5 mm', 1, 0.1), '-0.4 mm');
  assert.equal(stepText('h = inputs.height', 1), 'h = inputs.height');
  assert.equal(stepFor({}), 1); assert.equal(stepFor({ shiftKey: true }), 10); assert.equal(stepFor({ altKey: true }), 0.1);
});

test('a spline point is typed as X and Y, through-point or control-point spline; a minus sign opens a coordinate box only', () => {
  for (const spline of ['through', 'control', 'control5']) assert.deepEqual(typedFields('spline', { spline }, null).map(f => f.label), ['X', 'Y'], spline);
  assert.deepEqual(typedPoint('spline', { points: [at([0, 0])] }, [0.02, -0.005], [1, 1]), [0.02, -0.005]);       // where typed, not toward the pointer
  assert.equal(typedPoint('spline', null, [0.02, NaN], [0, 0]), null);
  assert.ok(opensTyped('3', typedFields('circle', {}, { center: at([0, 0]) })));
  assert.ok(opensTyped('-', typedFields('spline', {}, null)) && opensTyped('-', typedFields('point', {}, null)));
  assert.ok(!opensTyped('-', typedFields('circle', {}, { center: at([0, 0]) })), 'a radius is not below zero');
  assert.ok(!opensTyped('3', null) && !opensTyped('x', typedFields('spline', {}, null)));
});
