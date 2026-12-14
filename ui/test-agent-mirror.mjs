// The live window mirror (src/agentMirror.js): model <-> scene coordinates and the camera handed between an agent and the window.
import assert from 'node:assert/strict';
import { cameraPose, modelToScene, sceneToModel, windowCamera } from './src/agentMirror.js';

const near = (a, b, tolerance = 1e-6) => a.every((v, i) => Math.abs(v - b[i]) < tolerance);

// model Z up in mm, scene Y up in metres: model (x, y, z) is scene (x, z, -y)
assert.deepEqual(modelToScene([1000, 2000, 3000]), [1, 3, -2]);
assert.ok(near(sceneToModel(modelToScene([12, -34, 56])), [12, -34, 56]));

// an agent looking from the front (-Y) at a 1000 mm tall view: the eye is in front of the target, in the scene's +Z
const fov = 45;
const pose = cameraPose({ target_mm: [0, 0, 500], direction: [0, -1, 0], up: [0, 0, 1], height_mm: 1000 }, fov);
assert.ok(near(pose.target, [0, 0.5, 0]));
assert.ok(pose.position[2] > 0 && Math.abs(pose.position[0]) < 1e-9 && Math.abs(pose.position[1] - 0.5) < 1e-9);

// straight down: a hair of tilt towards the view's up, so the orbit controls have a direction
const top = cameraPose({ target_mm: [0, 0, 0], direction: [0, 0, 1], up: [0, 1, 0], height_mm: 1000 }, fov);
assert.ok(top.position[1] > 0 && Math.abs(top.position[2]) > 0);

// the window's camera back in model terms: the direction from the target to the eye, the height shown
const seen = windowCamera(pose.position, pose.target, 1.2, 'perspective');
assert.ok(near(seen.target_mm, [0, 0, 500]));
assert.ok(near(seen.direction, [0, -1, 0]));
assert.equal(seen.height_mm, 1200);
console.log('agent mirror: ok');
