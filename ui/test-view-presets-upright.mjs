// The top and bottom views come out square to the model axes once the orbit controls have run (the top view came out 45 degrees off).
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { presetPose, toModel } from './src/namedViews.js';

const round = vector => toModel(vector.toArray()).map(v => Math.round(v * 1e4) / 1e4 + 0);

function screenAxes(id, from) {
  const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 100), controls = new OrbitControls(camera);
  const target = [0.3, 0.1, -0.2], pose = presetPose(id, target, 2);
  camera.position.fromArray(from); controls.target.fromArray(target); controls.update();
  camera.position.fromArray(pose.position.map((v, i) => (i === 1 ? v : v + 4e-16)));   // the rounding a tween's last step can leave
  controls.update(); controls.update();   // the controls run every frame
  camera.updateMatrixWorld();
  return { right: round(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0)), up: round(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 1)) };
}

for (const from of [[2, 1.5, 2], [-1, 0.5, 3], [0.3, 3, -0.2]]) {
  test(`the views are square to the model axes coming from ${from}`, () => {
    assert.deepEqual(screenAxes('top', from), { right: [1, 0, 0], up: [0, 1, 0] });
    assert.deepEqual(screenAxes('bottom', from), { right: [1, 0, 0], up: [0, -1, 0] });
    assert.deepEqual(screenAxes('front', from), { right: [1, 0, 0], up: [0, 0, 1] });
    assert.deepEqual(screenAxes('right', from), { right: [0, 1, 0], up: [0, 0, 1] });
  });
}
