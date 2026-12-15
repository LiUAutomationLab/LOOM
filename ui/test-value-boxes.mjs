// The gap audit of 2026-12-13: what a value box shows while typing is what Enter takes, for lengths and for angles.
import test from 'node:test';
import assert from 'node:assert/strict';
import { evalAngle, evalDimension, dimensionLabel, emptySketch, addPoint, addEdge, setAngle, edgesOf } from './src/sketch/sketchModel.js';
import { dimensionHints } from './src/sketch/sketchExprHint.js';
import { withPrefix } from './src/expressionHints.js';

const rows = [{ name: 'w', type: 'Length', default: '40 mm' }, { name: 'h', type: 'Length', default: 'configuration.w / 2' }, { name: 'tilt', type: 'Angle', default: '40 deg' },
  { name: 'loop', type: 'Length', default: 'configuration.loop + 1 mm' }];
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} is not ${b}`), degrees = text => evalAngle(text, rows) * 180 / Math.PI;

test('a size driven by a parameter that is an equation has its value (it was "?" and the sketch stopped solving)', () => {
  near(evalDimension('inputs.h', rows), 0.02); near(evalDimension('wall = inputs.h / 2 + 1', rows), 0.011);
  assert.equal(dimensionLabel('inputs.h', rows), 'h = 20 mm');
  assert.equal(dimensionHints('inputs.h * 2', 'Length', rows).shown.value, '= 40 mm');
  assert.ok(Number.isNaN(evalDimension('inputs.loop', rows)), 'parameters in a ring give no value, and end');
});
test('angles take arithmetic, as lengths do', () => {
  near(degrees('90 - 30'), 60); near(degrees('inputs.tilt / 2'), 20); near(degrees('90 deg - inputs.tilt'), 50); near(degrees('30'), 30); near(degrees('0.5 rad'), 90 / Math.PI);
  assert.ok(Number.isNaN(degrees('inputs.w')), 'a length is not an angle');
  let m = emptySketch(), a, b, line; [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 0.01, 0.01); [m, line] = addEdge(m, 'line', { a, b });
  assert.deepEqual(setAngle(m, edgesOf(m).find(edge => edge.name === line), null, '90 - 30').angles, ['90 deg - 30 deg']);
});
test('a parameter typed by its bare name is written as MT reads it', () => {
  assert.equal(withPrefix('w*2', rows), 'inputs.w*2'); assert.equal(withPrefix('wall = w/4', rows), 'wall = inputs.w/4');
  assert.equal(withPrefix('inputs.w + 5 mm', rows), 'inputs.w + 5 mm'); assert.equal(withPrefix('45 mm', rows), '45 mm');
  assert.equal(withPrefix('max(w, h)', rows), 'max(inputs.w, inputs.h)'); assert.equal(withPrefix('5 m', [{ name: 'm' }]), '5 m', 'a unit stays a unit');
});
test('a DXF is read in its own unit, and what is left out is named', async () => {
  const { dxfFacts, DXF_METRES } = await import('./src/sketch/sketchTools.js');
  const file = unit => ['0', 'SECTION', '2', 'HEADER', '9', '$INSUNITS', ' 70', `     ${unit}`, '0', 'ENDSEC', '0', 'SECTION', '2', 'ENTITIES', '0', 'LINE', '10', '0', '20', '0', '11', '2', '21', '0', '0', 'TEXT', '1', 'A', '0', 'INSERT', '2', 'BOLT', '0', 'ENDSEC'].join('\r\n');
  assert.deepEqual(dxfFacts(file(1)), { unit: 'in', skipped: { TEXT: 1, INSERT: 1 } });
  assert.equal(2 * DXF_METRES[dxfFacts(file(1)).unit], 0.0508); assert.equal(dxfFacts(file(4)).unit, 'mm'); assert.equal(dxfFacts(file(0)).unit, null);
});
test('the repair Make driven keeps the rims a size measured to', async () => {
  const { repairChoices } = await import('./src/sketch/sketchRepair.js'); const { readSketch, writeItem } = await import('./src/sketch/sketchModel.js');
  const size = 'dim distance c1 c2 #0 condition min k1 min k2 at 0mm 10mm flip';
  const model = readSketch(['point c1 0mm 0mm fixed', 'circle k1 c1 10mm', 'point c2 40mm 0mm', 'circle k2 c2 5mm', size], ['25 mm'], []);
  const made = repairChoices(model, null, [size], { writeItem }).find(row => row.kind === 'driven');
  assert.match(writeItem(made.model.items.at(-1)), /^ref /); assert.match(writeItem(made.model.items.at(-1)), /min k1 min k2/);
});
