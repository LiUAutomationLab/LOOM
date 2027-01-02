// The finish of a face in the 3D view (ui/src/faceFinish.js, sceneGeometry syncFaceTints). Run: node test-face-finish.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { FACE_FINISHES, faceFinishMaterial, grainKind, setStudio } from './src/faceFinish.js';
import { syncFaceTints } from './src/sceneGeometry.js';
import { paintBindings } from './src/p6/paintBindings.js';
import { glassThickness, physicalLook } from './src/renderStudio.js';

const body = () => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial()); mesh.userData = {}; return mesh; };
const look = (finish, more = {}) => ({ finish, centre: [1, 2, 3], axis: [0, 0, 1], along: [1, 0, 0], size: 2, ...more });
const ends = [2, 4, 6, 8, 10, 12];

test('each finish has its own way for the lines to run', () => {
  assert.deepEqual(FACE_FINISHES.map(finish => grainKind(look(finish))), [0, 1, 2, 3]);
  assert.equal(grainKind(look('brushed metal', { along: null })), 3);   // round a shaft
});

test('the middle and axis are put in the scene, whose up is Y', () => {
  const { uniforms } = faceFinishMaterial('#ffffff', look('sunray brushed')).userData.finish;
  assert.deepEqual(uniforms.finishCentre.value.toArray(), [1, 3, -2]);
  assert.deepEqual(uniforms.finishAxis.value.toArray().map(Math.abs), [0, 1, 0]);
});

test('the render mode gets real metal, the view its own look again', () => {
  const material = faceFinishMaterial('#ffffff', look('polished'));
  assert.equal(material.metalness, 0.1);
  setStudio(material, false); assert.equal(material.metalness, 1); assert.ok(material.roughness < 0.1);
  setStudio(material, true); assert.equal(material.metalness, 0.1);
  assert.equal(setStudio(new THREE.MeshStandardMaterial(), false), false);   // a plain coloured face is left alone
});

test('polished faces of one colour are drawn together; a coloured face as before', () => {
  const mesh = body();
  syncFaceTints(mesh, { face_ends: ends, face_tints: [[0, '#aaaaaa', {}, look('polished')], [2, '#aaaaaa', {}, look('polished')], [3, '#aaaaaa', {}, look('sunray brushed')], [5, '#ff0000']] });
  assert.equal(mesh.userData.tints.length, 3);
  const [sunray, plain, polished] = mesh.userData.tints;
  assert.equal(polished.geometry.index.count, 12);
  assert.equal(sunray.material.userData.finish.name, 'sunray brushed');
  assert.ok(plain.material.isMeshStandardMaterial && !plain.material.isMeshPhysicalMaterial && plain.material.polygonOffsetFactor === -1);
});

test('the Appearance dialog writes the finish, and keeps the colour when asked', () => {
  const row = paintBindings({ point: [0, 0, 0.01], solid: 'a.solid', colour: '#ffffff', opacity: 1, finish: 'polished', keepColour: true });
  assert.equal(row.bindings.finish, '"polished"'); assert.equal(row.bindings.colour, '""');
  assert.equal(paintBindings({ point: [0, 0, 0.01], solid: 'a.solid', colour: '#ffffff', opacity: 1 }).bindings.finish, undefined);
});

test('glass bends the light no more than its own thickness does', () => {
  const scene = new THREE.Vector3(0.16, 0.1, 0.05), pane = new THREE.BoxGeometry(0.037, 0.002, 0.037);
  assert.ok(Math.abs(glassThickness(scene, pane) - 0.002) < 1e-9);
  assert.ok(Math.abs(glassThickness(scene, new THREE.BoxGeometry(1, 1, 1)) - scene.length() * 0.05) < 1e-12);   // a thick body as before
  assert.equal(physicalLook({ category: 'ceramic', opacity: 0.16 }).roughness, 0);      // a clear crystal: sharp behind it
  assert.equal(physicalLook({ category: 'ceramic', opacity: 0.4 }).roughness, 0.04);   // tinted glass as before
  assert.equal(physicalLook({ category: 'metal', finish: 'polished' }).roughness, 0.07);
});
