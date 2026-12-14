import assert from 'node:assert/strict';
import test from 'node:test';
import { fitView, rememberView, selectionSpots } from './src/sketch/sketchInput.js';

test('spots of a selection: points and the outline of edges, nothing for what is not found', () => {
  const at = { a: [0.01, 0.02], b: [0.03, 0.04] };
  const spots = selectionSpots(['p:a', 'e:l1', 'p:zz', 'r:3'], name => at[name], { l1: [[0, 0], [0.05, 0.05]] });
  assert.deepEqual(spots, [[0.01, 0.02], [0, 0], [0.05, 0.05]]);
  assert.deepEqual(selectionSpots([], () => undefined), []);
});

test('fitting to a selection does not include the origin; fitting the sketch does', () => {
  const size = { w: 1000, h: 800 }, far = [[0.5, 0.5], [0.52, 0.51]];
  const withOrigin = fitView(far, size), without = fitView(far, size, 100, false);
  assert.ok(without.scale > withOrigin.scale * 5);
  assert.ok(Math.abs(without.ox + without.scale * 0.51 - 500) < 1e-6);
});

test('previous view keeps the last views, skips a repeat of the top one', () => {
  let h = [];
  const v = n => ({ scale: n, ox: 0, oy: 0 });
  h = rememberView(h, v(1)); h = rememberView(h, v(1)); h = rememberView(h, v(2));
  assert.deepEqual(h.map(x => x.scale), [1, 2]);
  assert.equal(rememberView(h, null), h);
  for (let i = 3; i < 40; i++) h = rememberView(h, v(i));
  assert.equal(h.length, 20); assert.equal(h[19].scale, 39);
});

import { placementKind } from './src/sketch/sketchInput.js';
test('a dimension between two points: the placement click chooses its kind', () => {
  const a = [0, 0], b = [0.04, 0.03];
  assert.equal(placementKind(a, b, [0.02, 0.06]), 'dx');         // above, between the sides
  assert.equal(placementKind(a, b, [0.02, -0.02]), 'dx');        // below
  assert.equal(placementKind(a, b, [0.07, 0.015]), 'dy');        // beside, between the heights
  assert.equal(placementKind(a, b, [-0.03, 0.01]), 'dy');
  assert.equal(placementKind(a, b, [0.02, 0.015]), 'distance');  // inside the box
  assert.equal(placementKind(a, b, [0.08, 0.08]), 'distance');   // off past a corner
  assert.equal(placementKind([0, 0], [0.05, 0], [0.01, 0.1]), 'dx');   // already level
  assert.equal(placementKind([0, 0], [0, 0.05], [0.1, 0.01]), 'dy');
});

import { quadrantSnap, pointerKind, POINTER_LABELS } from './src/sketch/sketchInput.js';
test('quadrant snap: the four sides of a circle, only the ones on an arc', () => {
  const px = ([u, v]) => [u * 1000, -v * 1000];      // 1 mm = 1 px, v up
  const circle = { c: [0, 0], r: 0.05 };
  assert.deepEqual(quadrantSnap(circle, 51, 1, px, 8).angle, 0);                   // right, 1 px off
  assert.ok(Math.abs(quadrantSnap(circle, 1, -49, px, 8).at[1] - 0.05) < 1e-12);    // top (screen y is down)
  assert.equal(quadrantSnap(circle, 35, -35, px, 8), null);                         // 45 degrees: no quadrant near
  const upper = { c: [0, 0], r: 0.05, start: 0, sweep: Math.PI };                  // the upper half, counter-clockwise
  assert.equal(quadrantSnap(upper, 0, 51, px, 8), null);                           // the bottom is off the arc
  assert.ok(quadrantSnap(upper, 0, -51, px, 8));                                   // the top is on it
  const clockwise = { c: [0, 0], r: 0.05, start: 0, sweep: -Math.PI };             // the lower half
  assert.ok(quadrantSnap(clockwise, 0, 51, px, 8)); assert.equal(quadrantSnap(clockwise, 0, -51, px, 8), null);
  assert.equal(quadrantSnap(null, 0, 0, px), null);
  assert.equal(pointerKind({ quadrant: [0, 0], onEdges: ['c1'] }), 'quadrant'); assert.equal(POINTER_LABELS.quadrant, 'quadrant');
});

import { autoLevel } from './src/sketch/sketchInput.js';
test('a nearly level or upright line is named before the click', () => {
  assert.equal(autoLevel([0, 0], [0.1, 0.002]), 'horizontal');
  assert.equal(autoLevel([0, 0], [-0.1, 0.004]), 'horizontal');
  assert.equal(autoLevel([0, 0], [0.002, 0.1]), 'vertical');
  assert.equal(autoLevel([0, 0], [0.1, 0.01]), null);
  assert.equal(autoLevel([0, 0], [0, 0]), null);
  assert.equal(autoLevel(null, [1, 1]), null);
});

import { angleSnap } from './src/sketch/sketchInput.js';
test('angle snap turns a line near a multiple of the step onto it, keeping its length', () => {
  const at = degrees => [0.1 * Math.cos(degrees * Math.PI / 180), 0.1 * Math.sin(degrees * Math.PI / 180)];
  const snapped = angleSnap([0, 0], at(44), 15, 2);
  assert.equal(snapped.angle, 45);
  assert.ok(Math.abs(Math.hypot(...snapped.at) - 0.1) < 1e-12 && Math.abs(snapped.at[0] - snapped.at[1]) < 1e-12);
  assert.equal(angleSnap([0, 0], at(37), 15, 2), null);                         // 7 degrees from 45, 7 from 30: too far
  assert.equal(angleSnap([0, 0], at(45), 15, 2), null);                         // already on it
  assert.equal(angleSnap([0, 0], at(46), 0, 2), null);                          // off
  assert.equal(angleSnap([0, 0], at(-89), 15, 2).angle, 270);                   // below: reported 0..360
  assert.equal(angleSnap([0.02, 0.01], [0.02, 0.01], 15, 2), null);
});

import { angleSideChoice } from './src/sketch/sketchInput.js';
test('angle between two lines: the click chooses which of the four angles', () => {
  const first = { a: [0, 0], b: [0.1, 0] }, second = { a: [0, 0], b: [0.1, 0.1] };          // 45 degrees counter-clockwise
  const inside = angleSideChoice(first, second, [0.05, 0.02]);                              // between the two rays: the 45
  assert.equal(inside.flip, false); assert.ok(Math.abs(inside.degrees - 45) < 1e-9);
  const opposite = angleSideChoice(first, second, [-0.05, -0.02]);                          // the vertically opposite sector: also 45
  assert.equal(opposite.flip, false);
  const above = angleSideChoice(first, second, [-0.02, 0.05]);                              // between the second ray and the first line's other ray: 135
  assert.equal(above.flip, true); assert.ok(Math.abs(above.degrees - 135) < 1e-9);
  assert.equal(angleSideChoice(first, { a: [0, 0.1], b: [0.1, 0.1] }, [0, 0]), null);       // parallel
  assert.equal(angleSideChoice(first, second, [0, 0]), null);                               // on the crossing
  const shifted = angleSideChoice({ a: [1, 1], b: [1.1, 1] }, { a: [1.05, 0.9], b: [1.05, 1.2] }, [1.02, 1.05]);   // crossing at (1.05, 1): 90 degrees counter-clockwise
  assert.ok(Math.abs(shifted.degrees - 90) < 1e-9);
});

import { lengthSnap } from './src/sketch/sketchInput.js';
test('length snap: the length goes to whole grid steps, the direction stays', () => {
  const near = lengthSnap([0, 0], [0.0223, 0.0], 0.005);
  assert.ok(Math.abs(near.length - 0.020) < 1e-12 && Math.abs(near.at[0] - 0.02) < 1e-12 && near.at[1] === 0);
  const slanted = lengthSnap([0.01, 0.01], [0.01 + 0.0307 * Math.cos(1), 0.01 + 0.0307 * Math.sin(1)], 0.005);
  assert.ok(Math.abs(slanted.length - 0.030) < 1e-12);
  assert.ok(Math.abs(Math.atan2(slanted.at[1] - 0.01, slanted.at[0] - 0.01) - 1) < 1e-9);
  assert.equal(lengthSnap([0, 0], [0.0001, 0], 0.005).length, 0.005);                       // never shorter than one step
  assert.equal(lengthSnap([0, 0], [0, 0], 0.005), null);
  assert.equal(lengthSnap([0, 0], [1, 1], 0), null);
});

import { tangentAtEnd, tangentArcFrom, arcPoints } from './src/sketch/sketchInput.js';
test('a tangent arc leaves the last edge along its direction', () => {
  const pts = { p1: [0, 0], p2: [0.05, 0], c: [0.05, -0.02], p3: [0.07, -0.02] };
  const pointOf = name => pts[name];
  const line = { t: 'line', a: 'p1', b: 'p2' };
  assert.deepEqual(tangentAtEnd(line, 'p2', pointOf), [1, 0]);                         // keeps going right
  assert.deepEqual(tangentAtEnd(line, 'p1', pointOf), [-1, 0]);                        // from the other end: left
  assert.equal(tangentAtEnd(line, 'zz', pointOf), null);
  // an arc about c, counter-clockwise from p2 (top of the circle, 90 degrees) to p3... p3 is at angle 0: use a clockwise one from top to right
  const arc = { t: 'arc', c: 'c', a: 'p2', b: 'p3', cw: true };                        // top of the circle to its right side, going clockwise
  const out = tangentAtEnd(arc, 'p3', pointOf);                                        // clockwise at the right side heads down
  assert.ok(Math.abs(out[0]) < 1e-9 && Math.abs(out[1] + 1) < 1e-9);
  const turn = tangentArcFrom([0.05, 0], [1, 0], [0.07, 0.02]);                        // leave going right, end up and to the right: turn left
  assert.equal(turn.cw, false); assert.ok(Math.abs(turn.radius - 0.02) < 1e-12 && Math.abs(turn.centre[0] - 0.05) < 1e-12 && Math.abs(turn.centre[1] - 0.02) < 1e-12);
  assert.equal(tangentArcFrom([0, 0], [1, 0], [0.04, -0.02]).cw, true);                // down and right: turn right
  assert.equal(tangentArcFrom([0, 0], [1, 0], [0.05, 0]), null);                       // straight ahead: no arc
  const pts2 = arcPoints(turn.centre, turn.radius, [0.05, 0], [0.07, 0.02], false);
  assert.ok(Math.hypot(pts2[0][0] - 0.05, pts2[0][1]) < 1e-12 && Math.hypot(pts2[48][0] - 0.07, pts2[48][1] - 0.02) < 1e-12);
});

import { parallelSnap } from './src/sketch/sketchInput.js';
test('parallel snap: a line being drawn lines up with another line', () => {
  const px = ([u, v]) => [u * 1000, -v * 1000];
  const lines = [{ name: 'l1', a: [0, 0.1], b: [0.1, 0.2] }, { name: 'l2', a: [0, 0], b: [0.1, 0] }];     // 45 degrees, and level
  const near = parallelSnap([0.02, 0.0], px([0.07, 0.054]), lines, px, 7);                              // from the start, almost 45 degrees (54 vs 50 mm up: about 3 px off)
  assert.equal(near.kind, 'parallel'); assert.equal(near.edge, 'l1');
  assert.ok(Math.abs((near.point[1] - px([0.02, 0])[1]) / (near.point[0] - px([0.02, 0])[0]) + 1) < 1e-9);   // exactly 45 degrees on screen
  assert.equal(parallelSnap([0, 0], px([0.07, 0.03]), lines, px, 7), null);                             // 23 degrees: none
  assert.equal(parallelSnap([0, 0], px([0.001, 0.001]), lines, px, 7), null);                           // too close to the start
});

import { ellipseQuadrantSnap } from './src/sketch/sketchInput.js';
test('ellipse quadrant snap: the four axis ends, following the turn', () => {
  const px = ([u, v]) => [u * 1000, -v * 1000];
  const flat = { c: [0, 0], rx: 0.04, ry: 0.02 };
  assert.equal(ellipseQuadrantSnap(flat, 41, 1, px, 8).angle, 0);                                      // end of the major axis
  assert.ok(Math.abs(ellipseQuadrantSnap(flat, 1, -21, px, 8).at[1] - 0.02) < 1e-12);                  // top of the minor axis
  assert.equal(ellipseQuadrantSnap(flat, 28, -14, px, 8), null);                                       // on the rim between: none
  const tilted = { c: [0, 0], rx: 0.04, ry: 0.02, turn: 90 };                                          // major axis now points up
  const top = ellipseQuadrantSnap(tilted, 0, -40, px, 8);
  assert.ok(top && Math.abs(top.at[0]) < 1e-12 && Math.abs(top.at[1] - 0.04) < 1e-12);
  assert.equal(ellipseQuadrantSnap({ c: [0, 0], rx: 0, ry: 0.02 }, 0, 0, px, 8), null);
});
