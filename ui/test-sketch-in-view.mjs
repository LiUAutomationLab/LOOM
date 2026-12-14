// Audit SK-019 (2026-12-08): the part shaded behind a sketch (the real 3D view, normal to the plane at the editor's scale and pan) and orbit with a
// Normal to snap-back. The arithmetic (sketchCamera.js), the 3D view's side run on a three.js scene without a browser (sketchInViewScene.js), and
// source checks for the wiring in the editor, the 3D view, the ribbon and the CSS.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import * as THREE from 'three';
import { orbitLook, sketchCamera, sketchFrame, sketchSegments, turnedAway } from './src/sketch/sketchCamera.js';
import { orbitLines } from './src/sketch/sketchInView.js';

const sub = (a, b) => a.map((c, i) => c - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => { const l = Math.hypot(...a); return a.map(c => c / l); };

// Where a model point lands on the 3D canvas for an orthographic camera with the view's up at model +z (as the 3D view keeps it).
function screenOf(point, pose, canvas, scale) {
  const forward = unit(sub(pose.target, pose.position)), right = unit(cross(forward, [0, 0, 1])), up = cross(right, forward), d = sub(point, pose.target);
  return [canvas.left + canvas.width / 2 + dot(d, right) * scale, canvas.top + canvas.height / 2 - dot(d, up) * scale];
}

const PLANES = [
  { name: 'XY', normal: [0, 0, 1] }, { name: 'XY from below', normal: [0, 0, -1] }, { name: 'XZ', normal: [0, -1, 0] }, { name: 'YZ', normal: [1, 0, 0] },
  { name: 'a slanted face', normal: unit([0.3, -0.5, 0.8]), origin: [0.02, -0.01, 0.05] },
];

test('the 3D camera puts every plane point where the editor draws it, for every kind of plane', () => {
  const view = { scale: 2500, ox: 380, oy: 340 }, editor = { left: 100, top: 60, width: 900, height: 700 };
  for (const canvas of [{ left: 100, top: 60, width: 900, height: 700 }, { left: 140, top: 60, width: 860, height: 680 }]) {   // the same box, and a canvas a little inside the editor
    for (const plane of PLANES) {
      const pose = sketchCamera({ plane, view, editor, canvas, distance: 2 }), { origin, u, v } = sketchFrame(plane);
      assert.ok(Math.abs(pose.half - canvas.height / (2 * view.scale)) < 1e-12);
      for (const [a, b] of [[0, 0], [0.04, 0], [0, 0.03], [-0.05, 0.02], [0.1, -0.07]]) {
        const point = origin.map((c, i) => c + a * u[i] + b * v[i]), seen = screenOf(point, pose, canvas, view.scale);
        const drawn = [editor.left + view.ox + a * view.scale, editor.top + view.oy - b * view.scale];
        assert.ok(Math.hypot(seen[0] - drawn[0], seen[1] - drawn[1]) < 0.05, `${plane.name} (${a}, ${b}): 3D ${seen} vs sketch ${drawn}`);
      }
    }
  }
});

test('the camera stands on the side the plane faces, far enough back; turning away is found, half a degree is not', () => {
  const pose = sketchCamera({ plane: { normal: [0, -1, 0] }, view: { scale: 1000, ox: 400, oy: 300 }, canvas: { left: 0, top: 0, width: 800, height: 600 }, distance: 3 });
  assert.deepEqual(pose.target.map(c => Math.round(c * 1e9) / 1e9), [0, 0, 0]);
  assert.ok(Math.abs(pose.position[1] + 3) < 1e-9);
  assert.equal(turnedAway(sub(pose.position, pose.target), [0, -1, 0]), false);
  assert.equal(turnedAway([0, -1, 0.004], [0, -1, 0]), false);   // about 0.2 degrees
  assert.equal(turnedAway([0, -1, 0.1], [0, -1, 0]), true);
  const top = sketchCamera({ plane: { normal: [0, 0, 1] }, view: { scale: 1000, ox: 400, oy: 300 }, canvas: { left: 0, top: 0, width: 800, height: 600 }, distance: 3 });
  assert.equal(turnedAway(sub(top.position, top.target), [0, 0, 1]), false);   // the hair off the normal that keeps an up direction is not a turn
});

test('the sketch on its plane: edges as model segments, construction apart; orbit first looks 35 degrees off the normal', () => {
  const plane = { normal: [0, -1, 0], origin: [0, 0.01, 0] };
  const segments = sketchSegments(plane, [[[0, 0], [0.01, 0], [0.01, 0.02]]]);
  assert.equal(segments.length, 4);
  assert.deepEqual(segments[3].map(c => Math.round(c * 1e9) / 1e9), [0.01, 0.01, 0.02]);   // u = x, v = z on the front plane
  const edges = [{ name: 'a' }, { name: 'b' }, { name: 'c' }];
  const split = orbitLines(edges, edge => edge.name === 'c' ? [[0, 0]] : [[0, 0], [1, 1]], edge => edge.name === 'b');
  assert.equal(split.lines.length, 1); assert.equal(split.construction.length, 1);   // a one-point outline is left out
  for (const p of PLANES) { const look = orbitLook(p), n = sketchFrame(p).n; assert.ok(Math.abs(Math.acos(dot(look, n)) * 180 / Math.PI - 35) < 1e-6, p.name); }
});

// The 3D view's side, on a real three.js scene with a stand-in canvas, controls and editor.
function rig() {
  const events = new EventTarget(); globalThis.window = events;
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(45, 800 / 600, 0.01, 10000);
  camera.position.set(1, 1, 1);
  const controls = { target: new THREE.Vector3(), enableDamping: true, update() { camera.lookAt(this.target); } };
  const box = { left: 0, top: 0, width: 800, height: 600 }, container = { getBoundingClientRect: () => box };
  const grid = new THREE.Object3D(); grid.visible = true;
  const old = new THREE.Object3D(); old.userData.sketch = 'Sketch1'; scene.add(old);
  const calls = { ortho: [], own: 0, moves: 0 }, heard = [];
  for (const name of ['mt-sketch-turned', 'mt-sketch-normal']) events.addEventListener(name, () => heard.push(name));
  return { events, scene, camera, controls, grid, old, calls, heard, editor: { isConnected: true, getBoundingClientRect: () => box } , container };
}

test('drawing: the view follows the editor, the grid and the old copy of the sketch hide; a turn sends the editor to orbit', async () => {
  const { attachSketchInView } = await import('./src/sketch/sketchInViewScene.js');
  const r = rig();
  const hook = attachSketchInView({ scene: r.scene, getCamera: () => r.camera, controls: r.controls, container: r.container, wake: () => {}, ortho: half => r.calls.ortho.push(half), ownCamera: () => { r.calls.own++; }, hidden: () => [r.grid], animateTo: () => { r.calls.moves++; } });
  const plane = { normal: [0, -1, 0], origin: [0, 0, 0] }, send = detail => r.events.dispatchEvent(new CustomEvent('mt-sketch-in-view', { detail }));
  send({ action: 'follow', plane, view: { scale: 2000, ox: 400, oy: 300 }, editor: r.editor, name: 'Sketch1' });
  assert.deepEqual(r.calls.ortho, [600 / 4000]);
  assert.equal(r.grid.visible, false); assert.equal(r.old.visible, false);
  const look = r.camera.position.clone().sub(r.controls.target).normalize();
  assert.ok(look.distanceTo(new THREE.Vector3(0, 0, 1)) < 1e-9, 'scene +z is model -y: in front of the front plane');   // model (x, y, z) is scene (x, z, -y)
  hook.moved(); assert.deepEqual(r.heard, []);
  r.camera.position.set(1, 0.5, 2); hook.moved(); assert.deepEqual(r.heard, ['mt-sketch-turned']);
  // orbit: the sketch is drawn in the scene, the grid back, the preferred camera on, Normal To goes back to drawing
  send({ action: 'orbit', plane, name: 'Sketch1', lines: [[[0, 0], [0.01, 0]]], construction: [] });
  assert.equal(r.grid.visible, true); assert.equal(r.calls.own, 1);
  const drawn = r.scene.children.find(item => item.userData.sketchInView);
  assert.equal(drawn.children.length, 2);
  assert.equal(hook.command('view:normal-to'), true); assert.deepEqual(r.heard, ['mt-sketch-turned', 'mt-sketch-normal']);
  assert.equal(hook.command('view:iso'), false);
  send({ action: 'follow', plane, view: { scale: 2000, ox: 400, oy: 300 }, editor: r.editor, name: 'Sketch1' });
  assert.equal(drawn.children.length, 0); assert.equal(r.grid.visible, false); assert.equal(hook.command('view:normal-to'), false);
  // the sketch closes: everything as it was
  send({ action: 'end' });
  assert.equal(r.grid.visible, true); assert.equal(r.old.visible, true); assert.equal(r.calls.own, 2);
  hook.dispose();
});

const editor = readFileSync('src/sketch/SketchEditor.jsx', 'utf8'), keys = readFileSync('src/sketch/sketchKeyHandler.js', 'utf8'), view3d = readFileSync('src/ThreeWireframe.jsx', 'utf8');
const css = readFileSync('src/sketch/sketch.css', 'utf8'), ribbon = readFileSync('src/commandMap.js', 'utf8');
test('wiring: the editor follows and orbits, the 3D view hooks in, the ribbon has the buttons, orbit hands the mouse over', () => {
  assert.match(editor, /useSketchInView\(\{ host, plane: session\.plane, view: v, size/);
  assert.match(editor, /data-orbit=\{orbit \? 'on' : undefined\}/);
  assert.match(readFileSync('src/sketch/sketchP3Commands.js', 'utf8'), /name === 'orbit'/); assert.match(readFileSync('src/sketch/sketchP3Commands.js', 'utf8'), /name === 'toggle-shaded'/);      // moved out of the editor (audit SK-046)
  assert.match(readFileSync('src/sketch/sketchP3Commands.js', 'utf8'), /if \(name === 'look'\) \{ setOrbit\(false\)/);   // Look at is Normal to as well      // moved out of the editor (audit SK-046)
  assert.match(keys, /orbitNow\.current && event\.type === 'keydown'[\s\S]{0,300}event\.key === 'Escape'\) \{ setOrbit\(false\)/);   // Esc leaves orbit, it does not cancel the sketch
  assert.match(view3d, /attachSketchInView\(\{/); assert.match(view3d, /sketchInView\.moved\(\)/); assert.match(view3d, /if\(sketchInView\.command\(action\)\)return;/); assert.match(view3d, /sketchInView\.dispose\(\)/);
  assert.match(ribbon, /action: 'sketch:orbit'/); assert.match(ribbon, /action: 'sketch:toggle-shaded'/);
  assert.match(css, /\.sketch-editor\[data-orbit="on"\] \{[^}]*pointer-events: none/);
  assert.match(css, /\.sketch-editor\[data-shaded="on"\] \{ background: color-mix/);
});
