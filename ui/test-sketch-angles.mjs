import assert from 'node:assert/strict';
import { angleOf, readDegrees, readSketch, removeSelected, setAngle, writeSketch } from './src/sketch/sketchModel.js';

const model = readSketch(['point a 0 0', 'point b 0.1 0.1', 'point c 0.1 0', 'point d 0.1 -0.1', 'line l1 a b', 'line l2 c d']);
const l1 = model.items.find(i => i.name === 'l1'), l2 = model.items.find(i => i.name === 'l2');
assert.ok(Math.abs(angleOf(model, l1) - 45) < 1e-9);
assert.ok(Math.abs(angleOf(model, l2) + 90) < 1e-9);
assert.ok(Math.abs(angleOf(model, l2, l1) + 135) < 1e-9, 'directed from the first line to the second');

// an angle is added, then edited, and reads back
let m = setAngle(model, l1, null, 30);
assert.ok(writeSketch(m).includes('dim angle l1 30'));
m = setAngle(m, l1, null, 35.5);
assert.equal(m.items.filter(i => i.t === 'dim').length, 1);
assert.ok(writeSketch(m).includes('dim angle l1 35.5'));
m = setAngle(m, l2, l1, -120);
assert.ok(writeSketch(m).includes('dim angle l1 l2 -120'));
assert.deepEqual(writeSketch(readSketch(writeSketch(m))), writeSketch(m));

// deleting a line takes its angle, and deleting the angle keeps the lines
assert.equal(removeSelected(m, new Set(['e:l1'])).items.some(i => i.t === 'dim'), false);
const idx = m.items.findIndex(i => i.t === 'dim');
assert.equal(removeSelected(m, new Set([`r:${idx}`])).items.filter(i => i.t === 'line').length, 2);

for (const [text, value] of [['30', 30], ['-45.5', -45.5], ['90 deg', 90], ['12°', 12]]) assert.equal(readDegrees(text), value, text);
for (const bad of ['', 'inputs.a', '30 mm', 'x', '1e2']) assert.ok(Number.isNaN(readDegrees(bad)), bad);

console.log('sketch angles ok');

// ---- angles that follow a parameter: the angles list and @i
import { angleLabel, evalAngle } from './src/sketch/sketchModel.js';
const named = setAngle(model, l1, null, 'tilt = 30 deg');
assert.deepEqual(named.angles, ['tilt = 30 deg']);
assert.ok(writeSketch(named).includes('dim angle l1 @0'));
const again = setAngle(named, l1, null, 'inputs.tilt');                 // edits the entry, adds none
assert.deepEqual(again.angles, ['inputs.tilt']);
assert.equal(again.items.filter(i => i.t === 'dim').length, 1);
const second = setAngle(again, l2, l1, '0.5 rad');
assert.deepEqual(second.angles, ['inputs.tilt', '0.5 rad']);
assert.ok(writeSketch(second).includes('dim angle l1 l2 @1'));
// back to a plain number frees the entry
const plain = setAngle(second, l2, l1, 45);
assert.deepEqual(plain.angles, ['inputs.tilt']);
assert.ok(writeSketch(plain).includes('dim angle l1 l2 45'));
// the list is read and written with the sketch, and tidied when an angle goes
const reread = readSketch(writeSketch(second), second.dims, second.angles);
assert.deepEqual(reread.angles, second.angles);
const firstAngle = second.items.findIndex(i => i.t === 'dim' && i.value === '@0');
const gone = removeSelected(second, new Set([`r:${firstAngle}`]));
assert.deepEqual(gone.angles, ['0.5 rad']);
assert.ok(writeSketch(gone).includes('dim angle l1 l2 @0'), 'the later entry moves up to @0');
// reading expressions
assert.ok(Math.abs(evalAngle('45') - Math.PI / 4) < 1e-12);
assert.ok(Math.abs(evalAngle('tilt = 90 deg') - Math.PI / 2) < 1e-12);
assert.ok(Math.abs(evalAngle('0.5 rad') - 0.5) < 1e-12);
assert.ok(Math.abs(evalAngle('inputs.tilt', [{ name: 'tilt', default: '60 deg' }]) - Math.PI / 3) < 1e-12);
assert.ok(Number.isNaN(evalAngle('inputs.nothing', [])));
assert.ok(Number.isNaN(evalAngle('30 mm')));
assert.equal(angleLabel(named, named.items.find(i => i.t === 'dim'), []), 'tilt 30°');
assert.equal(angleLabel(plain, plain.items.find(i => i.t === 'dim' && i.b), []), '45°');
console.log('sketch angle parameters ok');
