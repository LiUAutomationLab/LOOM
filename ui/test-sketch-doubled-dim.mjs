import assert from 'node:assert/strict';
import test from 'node:test';
import { axisSide, doubledAcross, mirrorPartner, partnerLine, placedTarget, readSketch } from './src/sketch/sketchModel.js';

// Half a plate drawn right of a vertical centre line and mirrored (sketch pass 3): the full width is the distance to the mirror image.
const plate = readSketch([
  'point p1 0mm 70mm', 'axis ax1 O p1', 'vertical ax1',
  'point p4 100mm 30mm', 'point p5 100mm 0mm', 'line l4 p4 p5', 'line l5 p5 O',
  'point p8 -100mm 30mm', 'point p9 -100mm 0mm', 'line l9 p8 p9', 'line l10 p9 O',
  'symmetric p4 p8 ax1', 'symmetric p5 p9 ax1',
  'point p10 70mm 15mm', 'point p11 -70mm 15mm', 'symmetric p10 p11 ax1', 'point lone 50mm 50mm',
]);

test('the side of the centre line a place is on', () => {
  assert.equal(axisSide(plate, 'ax1', [0.05, 0.01]), -axisSide(plate, 'ax1', [-0.05, 0.01]));
  assert.equal(axisSide(plate, 'ax1', [0, 0.03]), 0);
});

test('mirror images: by the symmetric rule, a point on the line is its own, and none without a rule', () => {
  assert.equal(mirrorPartner(plate, 'p10', 'ax1'), 'p11');
  assert.equal(mirrorPartner(plate, 'p9', 'ax1'), 'p5');
  assert.equal(mirrorPartner(plate, 'O', 'ax1'), 'O');
  assert.equal(mirrorPartner(plate, 'lone', 'ax1'), null);
  assert.equal(partnerLine(plate, 'l4', 'ax1'), 'l9');
  assert.equal(partnerLine(plate, 'l5', 'ax1'), 'l10');
});

test('a point to the centre line placed beyond it measures to the mirror image (the full width); on its own side, to the line', () => {
  const pick = { a: 'p10', b: 'O', kind: 'dx', toLine: 'ax1' };
  const beyond = placedTarget(plate, pick, [-0.03, -0.02]);
  assert.equal(beyond.b, 'p11');
  assert.equal(beyond.toLine, undefined);
  assert.equal(beyond.kind, 'dx');
  assert.deepEqual(beyond.at.map(v => Math.round(v * 1e6)), [-30000, -35000]);     // from the middle of p10 and p11 (0, 15 mm)
  assert.deepEqual(placedTarget(plate, pick, [0.03, -0.02]).b, 'O');
  const lone = doubledAcross(plate, { a: 'lone', b: 'O', kind: 'dx', toLine: 'ax1' }, [-0.03, 0]);
  assert.equal(lone.b, 'O', 'no mirror image: to the centre line ...');
  assert.equal(lone.doubled, true, '... holding half of the whole width typed (a revolved profile drawn on one side, pass 4)');
  assert.equal(doubledAcross(plate, { ...lone }, [0.06, 0]).doubled, undefined, 'back on its own side: not doubled');
});
