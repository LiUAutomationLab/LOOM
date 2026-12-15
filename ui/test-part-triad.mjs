// Audit AS-017 (2026-12-08): Move (drag) turns as well as moves, solves through the part's mates and stops at contact (ui/src/partTriad.js,
// server mtstudio/motion/part_drag.py). Run: node test-part-triad.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { TransformControls } from 'three/examples/jsm/controls/TransformControls.js';
import { handleAt, moveCopyBindings, movesAtAll, sceneToModelMove, triadStatus, turns } from './src/partTriad.js';

const near = (a, b, eps = 1e-9) => assert.ok(Math.abs(a - b) < eps, `${a} is not ${b}`);

test('a scene move is the model move of the same drag (scene x, y, z is model x, z, -y)', () => {
  // up in the scene (+y) is up in the model (+z); toward the viewer (+z scene) is -y in the model
  const up = sceneToModelMove(new THREE.Matrix4().makeTranslation(0.01, 0.02, 0.03).elements);
  assert.deepEqual(up.map(row => row[3]), [0.01, -0.03, 0.02]);
  assert.equal(turns(up), false);
  // a turn about the scene's y axis is a turn about the model's z axis, the same way round
  const spin = sceneToModelMove(new THREE.Matrix4().makeRotationY(Math.PI / 2).elements);
  near(spin[0][1], -1); near(spin[1][0], 1); near(spin[2][2], 1);
  assert.equal(turns(spin), true);
});

test('a free part writes a shift as dx, dy, dz and a turn as the matrix', () => {
  assert.deepEqual(moveCopyBindings([[1, 0, 0, 0.01], [0, 1, 0, -0.002], [0, 0, 1, 0]], 'block.solid'), { solid: 'block.solid', dx: '10 mm', dy: '-2 mm', dz: '0 mm' });
  const turned = moveCopyBindings([[0, -1, 0, 0.1], [1, 0, 0, 0], [0, 0, 1, 0]]);
  assert.equal(turned.matrix, '[0, -1, 0, 0.1, 1, 0, 0, 0, 0, 0, 1, 0]');
  assert.equal(movesAtAll([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]), false);
});

test('the chip says how the part moves and what stopped it', () => {
  assert.match(triadStatus(null, 'rotate'), /^Turn the part/);
  assert.equal(triadStatus({ kind: 'mates', module: 'onTable', stopped: false }, 'translate'), 'Moves as onTable allows');
  assert.equal(triadStatus({ kind: 'free', stopped: true, contact: 'body runs into stop' }, 'translate'), 'Stopped: body runs into stop');
  assert.match(triadStatus({ kind: 'joint', why: 'hinge (RevoluteJoint) places it by its joint: ... Drag parts instead' }), /Drag parts/);
});

test('the 3D view hands Move (drag) to the part triad, and the app answers its engine questions', () => {
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /action==='view:move-triad'&&event\.detail\?\.id\)partTriad\.start\(event\.detail\)/);
  assert.match(view, /attachPartTriad\(\{scene,/);
  assert.match(view, /partTriad\.dispose\(\)/);
  const app = readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /const \{ command, params, quiet, reply \} = event\.detail/);
  assert.match(app, /reply\?\.\(result\)/);
  const triad = readFileSync(new URL('./src/partTriad.js', import.meta.url), 'utf8');
  assert.match(triad, /'motion\.drag_part'/);
  assert.match(triad, /'motion\.drag_write'/);
});

// A view of 800 x 600 at (100, 50), nothing drawn yet, and where a point of the scene is on it
function emptyView() {
  const heard = [], dom = { style: {}, ownerDocument: {}, getBoundingClientRect: () => ({ left: 100, top: 50, width: 800, height: 600 }), setPointerCapture() {}, releasePointerCapture() {},
    addEventListener: (name, run) => heard.push([name, run]), removeEventListener() {} };
  const camera = new THREE.PerspectiveCamera(45, 800 / 600, 0.001, 10), pivot = new THREE.Object3D(), scene = new THREE.Scene();
  camera.position.set(0.1, 0.2, 0.4); camera.lookAt(0, 0, 0); scene.add(pivot);
  const at = (eye, point) => { eye.updateMatrixWorld(); const flat = point.clone().project(eye); return { clientX: 100 + (flat.x + 1) * 400, clientY: 50 + (1 - flat.y) * 300, button: 0 }; };
  return { dom, camera, pivot, scene, at };
}
const arrowOf = triad => { triad.getHelper().updateMatrixWorld(true); return new THREE.Vector3(0.5, 0, 0).applyMatrix4(triad._gizmo.picker.translate.children.find(part => part.name === 'X').matrixWorld); };

test('a press finds the handle where it is now: before the first frame, after the view turned, and with the other camera', () => {
  const { dom, camera, pivot, scene, at } = emptyView();
  globalThis.document ??= { pointerLockElement: null };
  const triad = new TransformControls(camera, dom);
  triad.attach(pivot); scene.add(triad.getHelper());
  const twin = new TransformControls(camera, dom); twin.attach(pivot); scene.add(twin.getHelper());      // tells where the arrow is drawn
  assert.equal(handleAt(triad, camera, at(camera, arrowOf(twin))), 'X');      // no hover and no frame before it
  camera.position.set(-0.15, 0.3, 0.6); camera.lookAt(0, 0, 0);
  assert.equal(handleAt(triad, camera, at(camera, arrowOf(twin))), 'X');
  const flat = new THREE.OrthographicCamera(-0.4, 0.4, 0.3, -0.3, 0.001, 10);
  flat.position.set(0.3, 0.2, 0.3); flat.lookAt(0, 0, 0); twin.camera = flat;
  assert.equal(handleAt(triad, flat, at(flat, arrowOf(twin))), 'X');
  assert.equal(handleAt(triad, flat, { clientX: 110, clientY: 60, button: 0 }), null);      // beside the triad: the view has the press
});

test('a press on a handle is the triad\'s before the view hears it; a press beside it is the view\'s', () => {
  const source = readFileSync(new URL('./src/partTriad.js', import.meta.url), 'utf8');
  assert.match(source, /host = container\?\.parentElement/);      // above the container, whose own listeners drag a picked face and the size arrow
  assert.match(source, /!handleAt\(triad, getCamera\(\), event\)\) return;\r?\n    event\.stopPropagation\(\)/);
  assert.match(source, /host\?\.removeEventListener\('pointerdown', press, true\)/);
  assert.equal(typeof new TransformControls(new THREE.PerspectiveCamera(), emptyView().dom)._onPointerDown, 'function');
});
