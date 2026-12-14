import assert from 'node:assert/strict';
import test from 'node:test';
import { ARROW, angleArc, arrowPath, bracketDimension, gapDimension, radialDimension } from './src/sketch/sketchDimDraw.js';

const points = path => [...path.matchAll(/(-?\d+(?:\.\d+)?) (-?\d+(?:\.\d+)?)/g)].map(m => [Number(m[1]), Number(m[2])]);

test('an arrowhead has its tip where it is asked and its body behind the tip', () => {
  const [tip, left, right] = points(arrowPath([100, 50], [1, 0]));
  assert.deepEqual(tip, [100, 50]);
  assert.equal(left[0], 100 - ARROW); assert.equal(right[0], 100 - ARROW);
  assert.equal(left[1] + right[1], 100);                                   // the two corners sit either side of the line
});

test('a length: extension lines start off the geometry and run past the dimension line, arrowheads point out to the ends', () => {
  const d = bracketDimension([0, 100], [200, 100], [0, 60], [200, 60]);      // a horizontal length 40 px above the points
  assert.equal(d.inside, true);
  assert.equal(d.extensions.length, 2);
  const [from, to] = points(d.extensions[0]);
  assert.equal(from[1], 97); assert.equal(to[1], 55);                        // 3 px off the point, 5 px past the dimension line
  assert.deepEqual(points(d.line), [[0, 60], [200, 60]]);
  const [tipA] = points(d.arrows[0]), [tipB] = points(d.arrows[1]);
  assert.deepEqual([tipA, tipB], [[0, 60], [200, 60]]);
  assert.ok(points(d.arrows[0])[1][0] > 0 && points(d.arrows[1])[1][0] < 200);   // both bodies lie between the extension lines
});

test('a length too short for its arrowheads gets them outside, pointing in, and the line runs past the ends', () => {
  const d = bracketDimension([0, 100], [14, 100], [0, 60], [14, 60]);
  assert.equal(d.inside, false);
  const line = points(d.line);
  assert.ok(line[0][0] < 0 && line[1][0] > 14);
  assert.ok(points(d.arrows[0])[1][0] < 0 && points(d.arrows[1])[1][0] > 14);
});

test('points on the dimension line already (no offset) draw no extension lines', () => {
  const d = bracketDimension([0, 60], [200, 60], [0, 60], [200, 60]);
  assert.deepEqual(d.extensions, []);
});

test('a radius has an arrowhead on the rim and a diameter on both sides', () => {
  const r = radialDimension([50, 50], [80, 50]);
  assert.equal(r.arrows.length, 1);
  assert.deepEqual(points(r.arrows[0])[0], [80, 50]);
  assert.deepEqual(points(r.line), [[50, 50], [86, 50]]);
  const dia = radialDimension([50, 50], [80, 50], true);
  assert.equal(dia.arrows.length, 2);
  assert.deepEqual(points(dia.arrows[1])[0], [20, 50]);
});

test('a gap between two feet has an arrowhead at each, and none when it is too short', () => {
  assert.equal(gapDimension([0, 0], [0, 60]).arrows.length, 2);
  assert.equal(gapDimension([0, 0], [0, 10]).arrows.length, 0);
});

test('an angle is an arc over the smaller angle with a head at each end and the value outside its middle', () => {
  const arc = angleArc([0, 0], [100, 0], [0, 100]);                           // 90 degrees at the origin
  assert.ok(arc.path.startsWith('M38 0A38 38 0 0 1 0 38'));
  assert.ok(Math.abs(arc.sweep - Math.PI / 2) < 1e-9);
  assert.equal(arc.arrows.length, 2);
  assert.ok(arc.label[0] > 0 && arc.label[1] > 0 && Math.hypot(...arc.label) > 38);
  const reflex = angleArc([0, 0], [100, 0], [100, -1]);                       // nearly 0 degrees: too small for heads
  assert.equal(reflex.arrows.length, 0);
  assert.equal(angleArc([0, 0], [0, 0], [10, 0]), null);
  const back = angleArc([0, 0], [0, 100], [100, 0]);                          // the other way round: the sweep flag flips
  assert.ok(back.path.includes(' 0 0 0 '));
});

test('line, corner and three-point dimensions choose the sweep the sketch measures', () => {
  const end = [Math.cos(115 * Math.PI / 180) * 100, Math.sin(115 * Math.PI / 180) * 100];
  for (const [kind, degrees] of [['angle', 65], ['corner', 115], ['anglepts', 245]]) {
    const arc = angleArc([0, 0], [100, 0], end, 38, kind);
    assert.ok(Math.abs(arc.sweep * 180 / Math.PI - degrees) < 1e-8);
    assert.equal(arc.arrows.length, 2);
    if (degrees > 180) assert.ok(arc.path.includes(' 0 1 0 '));
  }
});
