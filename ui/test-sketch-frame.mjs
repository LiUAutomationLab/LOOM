// A sketch with an origin and a horizontal of its own is drawn on that plane (gap audit SK-004); the same rule as the kernel's sketch.framed.
import test from 'node:test';
import assert from 'node:assert/strict';
import { builtPlanes, frameOf, framedPlane, sketchPlane } from './src/sketchProfiles.js';
import { sketchFrame } from './src/sketch/sketchCamera.js';
import { planeAxes } from './src/sketch/sketchUnderlay.js';

const near = (a, b) => a.forEach((value, i) => assert.ok(Math.abs(value - b[i]) < 1e-9, `${a} is not ${b}`));
const TOP = { origin: [0, 0, 0.01], normal: [0, 0, 1] }, at = (...p) => ({ coordinates: p }), line = (a, b) => ({ startPoint: at(...a), endPoint: at(...b) });

test('origin and horizontal', () => {
  const plane = framedPlane(TOP, [at(0.1, 0.05, 0.3)], [line([0, 0, 0], [-1, -1, 2])]), h = Math.SQRT1_2;
  near(plane.origin, [0.1, 0.05, 0.01]); near(plane.xDirection, [h, h, 0]);
  for (const frame of [planeAxes(plane), frameOf(plane), sketchFrame(plane)]) { near(frame.u, [h, h, 0]); near(frame.v, [-h, h, 0]); }
  near(planeAxes(TOP).u, [1, 0, 0]);
});

test('the sketch is opened on its own plane, also when it does not solve', () => {
  const module = { name: 's2', class: 'Geometry.Sketches.Sketch', bindings: { plane: 'top.plane', origin: '[p.point]' } };
  const inputs = { plane: TOP, origin: [at(0.1, 0, 0)], horizontal: [] };
  const trace = [{ instance_path: 'm.top', operation: 'planeFromFace', outputs: { plane: TOP } }, { instance_path: 'm.s2', operation: 'createSketch', inputs, outputs: {} }];
  near(sketchPlane(module, [module], builtPlanes({ program_trace: trace })).origin, [0.1, 0, 0.01]);
  near(sketchPlane({ ...module, bindings: { plane: 'top.plane', origin: '[]' } }, [module], builtPlanes({ program_trace: trace })).origin, [0, 0, 0.01]);
  assert.equal(sketchPlane(module, [module], builtPlanes({ program_trace: trace.slice(0, 1) })), null);
});
