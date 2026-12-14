import assert from 'node:assert/strict';
import { faceSketchOrigin } from './src/sketch/sketchUnderlay.js';

// Sketch on a picked face (hand build item 15): the editor's plane origin must be the kernel's. Plane from face (a module's solid) uses the
// model origin projected onto the face plane; the clicked point is only the origin of Plane on face (no module).
const near = (a, b) => a.every((c, i) => Math.abs(c - b[i]) < 1e-12);
assert.ok(near(faceSketchOrigin([0.0176, 0.0229, 0.01], [0, 0, 1], 'Box1'), [0, 0, 0.01]), 'level top face: origin straight below/above the model origin');
assert.ok(near(faceSketchOrigin([0.03, 0.005, 0.02], [0, -2, 0], 'Box1'), [0, 0.005, 0]), 'normal need not be unit');
const s = Math.SQRT1_2, o = faceSketchOrigin([0.01, 0.01, 0.05], [s, s, 0], 'Wedge');
assert.ok(near(o, [0.01, 0.01, 0]), 'slanted face: (P.n) n');
assert.ok(near(faceSketchOrigin([0.01, 0.02, 0.03], [0, 0, 1], null), [0.01, 0.02, 0.03]), 'no module: the clicked point (Plane on face)');
console.log('face sketch origin: ok');
