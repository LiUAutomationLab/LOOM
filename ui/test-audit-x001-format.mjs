// Audit X-001 (round 3, 2026-12-09): the MT writers, the angle-in-radians display and the sketch's fillet / relation labels go through the
// one formatter (src/format.js), not copies of their own.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { angleIn, angleShown, mtAngle, mtLength, mtMillimetres } from './src/format.js';
import { formatAngleIn } from './src/documentSettings.js';
import { mmText } from './src/sketch3d/sketch3dModel.js';
import { describeRelation } from './src/sketch/sketchRelationList.js';

test('X-001: the MT writers write millimetres and degrees as before', () => {
  assert.equal(mtLength(0.0475), '47.5mm');
  assert.equal(mtLength(0.0123456789, 4), '12.3457mm');
  assert.equal(mtLength(0.012, 6, ' '), '12 mm');
  assert.equal(mtMillimetres(12.0004, 3), '12mm');
  assert.equal(mtAngle(30.0000001), '30 deg');
  assert.equal(mmText(0.0125), '12.5mm');
});

test('X-001: angles in radians come from the one formatter, and labels honour the document angle unit', () => {
  assert.equal(formatAngleIn, angleIn);
  assert.equal(angleIn(30, 'rad'), '0.524 rad');
  assert.equal(angleIn(30.25, 'deg', 1), '30.3°');
  assert.equal(angleShown(30, { units: 'mm', decimals: 3 }), '30°');
  assert.equal(angleShown(30, { units: 'mm', decimals: 3, angles: 'rad' }), '0.524 rad');
});

test('X-001: a sketch dimension written as a number is shown by the formatter', () => {
  const said = describeRelation({ items: [], dims: [], angles: [] }, { t: 'dim', kind: 'distance', a: 'p1', b: 'p2', value: '0.0125' });
  assert.equal(said.value, '12.5 mm');
});

test('X-001: no sketch module keeps its own millimetre writer', () => {
  for (const file of ['sketch/sketchModel.js', 'sketch/sketchTools.js', 'sketch/sketchGaps.js', 'sketch3d/sketch3dModel.js', 'sketch/sketchRelationList.js']) {
    const text = readFileSync(new URL(`./src/${file}`, import.meta.url), 'utf8');
    assert.doesNotMatch(text, /toFixed\(\d\)\)\}\s?mm`/, file);
  }
  assert.doesNotMatch(readFileSync(new URL('./src/documentSettings.js', import.meta.url), 'utf8'), /Math\.PI \/ 180/);
});
