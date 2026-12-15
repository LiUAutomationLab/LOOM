// The angle and length of a spline's handle as sizes (gap audit 2026-12-13, DM-020)
import assert from 'node:assert/strict';
import test from 'node:test';
import { pruneDimensions, readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { readSizes, writeSizes } from './src/sketch/sketchSizes.js';
import { handleMarks, handleSize, setHandleSize } from './src/sketch/sketchHandles.js';
import { CLICK_TOOLS, reverseSpline } from './src/sketch/sketchTools.js';

const rows = ['point a 0mm 0mm', 'point b 20mm 10mm', 'point c 40mm 0mm', 'spline s a b c handle a 30 pull 2 handle b 0', 'dim dx a c #0'], model = readSketch(rows, ['40 mm']);
const line = made => writeSketch(made).find(row => row.startsWith('spline'));

test('a typed length is a size, a plain number stays the pull, and an unchanged angle stays in the statement', () => {
  assert.deepEqual([handleSize(model, 'a').angle, handleSize(model, 'a').length, handleSize(model, 'b').length, handleSize(model, 'c')], ['30 deg', '2', '1', null]);
  const made = setHandleSize(model, 'a', { angle: '30 deg', length: '12 mm' });
  assert.deepEqual([line(made), made.dims, made.angles || []], ['spline s a b c handle b 0 handle a 30 pull #1', ['40 mm', '12 mm'], []]);
  const turned = setHandleSize(made, 'a', { angle: '45', length: '14 mm' });
  assert.deepEqual([line(turned), turned.dims, turned.angles], ['spline s a b c handle b 0 handle a @0 pull #1', ['40 mm', '14 mm'], ['45 deg']]);
  assert.equal(handleSize(turned, 'a').angle, '45 deg');
  const [, mark] = handleMarks(turned, [], 0.01);
  assert.equal(mark.text, '45°, 14 mm');
  assert.ok(Math.abs(Math.hypot(mark.to[0] - mark.from[0], mark.to[1] - mark.from[1]) - 0.014) < 1e-9);
  assert.equal(line(setHandleSize(turned, 'a', { angle: '45 deg', length: '1.5' })), 'spline s a b c handle b 0 handle a @0 pull 1.5');
});
test('what cannot be a handle is said', () => {
  assert.match(setHandleSize(model, 'c', { angle: '0', length: '1' }).error, /no tangent handle/);
  assert.match(setHandleSize(model, 'a', { angle: '30', length: '-2 mm' }).error, /above 0/);
  assert.match(setHandleSize(model, 'a', { angle: 'wide', length: '1' }).error, /Type the angle/);
});
test('the entries stay right when others go, keep their names, and go with the handle', () => {
  const made = setHandleSize(model, 'a', { angle: '45', length: '12 mm' });
  const pruned = pruneDimensions({ ...made, items: made.items.filter(item => item.t !== 'dim') });
  assert.deepEqual([line(pruned), pruned.dims], ['spline s a b c handle b 0 handle a @0 pull #0', ['12 mm']]);
  assert.deepEqual(pruneDimensions({ ...pruned, items: pruned.items.map(item => (item.t === 'spline' ? { ...item, handles: undefined } : item)) }).dims, []);
  const read = readSizes({ entities: ['spline s a b c handle a lean pull reach'], sizes: ['lean = 45 deg', 'reach = 12 mm'] });
  const named = setHandleSize({ ...readSketch([...rows.slice(0, 3), ...read.entities], read.dimensions), angles: read.angles }, 'a', { angle: '50', length: '13 mm' });
  const out = writeSizes({ entities: writeSketch(named), dims: named.dims, angles: named.angles });
  assert.ok(out.entities.includes('spline s a b c handle a lean pull reach'));
  assert.deepEqual(out.sizes, [{ name: 'reach', value: '13 mm' }, { name: 'lean', value: '50 deg' }]);
});
test('a new direction keeps the length, and Reverse refuses where the length would mean another run', () => {
  const made = setHandleSize(model, 'a', { angle: '30', length: '12 mm' });
  assert.match(line(CLICK_TOOLS['spline-handle'].make(made, [{ point: 'a' }, { world: [0, 0.01] }])), /handle a 90 pull #1$/);
  assert.match(line(reverseSpline(made, 's')), /^spline s c b a .*handle a -150 pull #1$/);
  assert.match(reverseSpline(setHandleSize(model, 'b', { angle: '0', length: '8 mm' }), 's').error, /plain pull/);
});
