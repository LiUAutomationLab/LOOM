// Audit AS-017 (2026-12-08): Move (drag) turns as well as moves, solves through the part's mates and stops at contact (ui/src/partTriad.js,
// server mtstudio/motion/part_drag.py). Run: node test-part-triad.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { moveCopyBindings, movesAtAll, sceneToModelMove, triadStatus, turns } from './src/partTriad.js';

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
