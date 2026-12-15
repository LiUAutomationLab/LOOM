// What the 3D sketch snaps to: only what can be seen, the one nearest the eye first; joint origins, work planes and names of driven sizes.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { sightLine } from './src/sightLine.js';
import { nearestSnap } from './src/mateSnaps.js';
import { bestSnap, freshName3D, readSketch3D, writeSketch3D } from './src/sketch3d/sketch3dModel.js';
import { addOrigin3D, datums3D, originOf, planes3D } from './src/sketch3d/sketch3dDatums.js';
import { addRelation3D, addSize3D, editSize3D, offers3D, said3D } from './src/sketch3d/sketch3dRules.js';

const block = (at, size = 1) => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(size, size, size), new THREE.MeshBasicMaterial()); mesh.position.set(...at); mesh.updateMatrixWorld(); return mesh; };
const cameras = { perspective: new THREE.PerspectiveCamera(45, 1, 0.01, 100), flat: new THREE.OrthographicCamera(-3, 3, 3, -3, 0.01, 100) };
for (const camera of Object.values(cameras)) { camera.position.set(0, 0, 10); camera.lookAt(0, 0, 0); camera.updateMatrixWorld(); }
const at = (...p) => new THREE.Vector3(...p);

for (const [name, camera] of Object.entries(cameras)) test(`a part hides what is behind it (${name})`, () => {
  const wall = block([0, 0, 0]), peg = block([0, 0, -3]), sight = sightLine({ getCamera: () => camera, meshes: () => [wall, peg] });
  assert.equal(sight.hides(at(0, 0, 0.5)), false);      // on its near face
  assert.equal(sight.hides(at(0.5, 0.5, 0.5)), false);      // its near corner
  assert.equal(sight.hides(at(0.1, 0.1, -0.5)), true);      // on its far face
  assert.equal(sight.hides(at(0, 0, -2)), true);
  assert.equal(sight.hides(at(2, 0, -2)), false);
  assert.equal(sight.hidesOwn(at(0.1, 0, 0), wall), false);      // the middle of its own body: an axis
  assert.equal(sight.hidesOwn(at(0.1, 0, -0.5), wall), true);      // the far side of its own body
  assert.equal(sight.hidesOwn(at(0, 0, -3), peg), true);      // inside its own body, with another in front
  wall.material.visible = false;      // the wireframe style
  assert.equal(sight.hides(at(0, 0, -2)), false);
});

test('what a section has cut away hides nothing', () => {
  const sight = sightLine({ getCamera: () => cameras.perspective, meshes: () => [block([0, 0, 0])], keeps: hit => hit.point.z < 0 });
  assert.equal(sight.hides(at(0, 0, -2)), false);
});

test('a hidden point is not snapped to; of several in sight the one nearest the eye is', () => {
  const far = { kind: 'point', at: [0, 0, 5], px: 1, deep: 5 }, near = { kind: 'point', at: [0, 0, 1], px: 6, deep: 1 }, beside = { kind: 'point', at: [0, 0, 1.1], px: 3, deep: 1.1 }, corner = { kind: 'vertex', at: [1, 0, 0], px: 2, deep: 1 }, face = { kind: 'face', at: [2, 0, 0], px: 0, deep: 1 };
  const eye = { far: row => row.deep, step: 0.2 };
  assert.equal(bestSnap([far, near, face], 10, eye), near);
  assert.equal(bestSnap([far, near, beside, face], 10, eye), beside);      // as near the eye: the mouse says
  assert.equal(bestSnap([far, corner, face], 10, { ...eye, seen: row => row !== far }), corner);
  assert.equal(bestSnap([far, face], 10, { ...eye, seen: () => false }), face);
  const pins = [{ at: 9, name: 'back' }, { at: 2, name: 'front' }];
  assert.equal(nearestSnap(pins, () => 3, 12, value => value).name, 'front');
  assert.equal(nearestSnap(pins, value => value, 12, value => value).name, 'front');
  assert.equal(nearestSnap(pins, () => 13, 12, value => value), null);
});

const MODEL = `MT A { outputs { output Solid body source steps.hung.solid; }
  steps { module Geometry.Solids.Box base; module Geometry.Joints.JointOrigin hung; hung.solid = base.solid; module Geometry.Planes.OffsetPlane roof; module Geometry.Sketches.Sketch3D way;
  module Geometry.Planes.PlaneAlongPath end; end.curve = way.path; } }`;
const WIRE = { meshes: [{ id: 'm1', output_port: 'body', ports: [{ kind: 'joint', name: 'mount', position: [0, 0, 0.02], direction: [0, 0, 1] }, { kind: 'pipe', name: 'out', position: [0, 0, 0], direction: [1, 0, 0] }] }] };

test('a joint origin goes in by its name: its point, then its axis for the line that leaves it', () => {
  const rows = datums3D(MODEL, 'way', WIRE).find(group => group.label === 'Joint origins').rows;
  assert.deepEqual(rows, [{ kind: 'origin', output: 'hung.solid mount', label: 'hung: mount' }]);
  let [model, name] = addOrigin3D(readSketch3D(['point a 0mm 0mm 20mm', 'point b 0mm 10mm 60mm', 'line l1 a b']), 'corner', 'hung.solid', 'mount', freshName3D, 'a');
  assert.equal(name, 'a');
  assert.deepEqual([model.references, model.picks, writeSketch3D(model)[0], originOf(model, 'a')], [['hung.solid'], ['Face("mount")'], 'corner a 0 0', { solid: 'hung.solid', origin: 'mount' }]);
  const offer = offers3D(model, ['l1']).relations.find(row => row.label === 'Along mount axis');
  model = addRelation3D(model, offer, freshName3D);
  assert.deepEqual(writeSketch3D(model).slice(-2), ['edge mount_axis 0 0', 'parallel l1 mount_axis']);
  assert.ok(!offers3D(model, ['l1']).relations.some(row => row.label === 'Along mount axis'));
});

test('the work planes a click can take: those the sketch does not make', () => {
  const built = [{ module: 'roof', origin: [0, 0, 0.07], normal: [0, 0, 1] }, { module: 'end', origin: [0, 0, 0], normal: [0, 0, 1] }];
  const planes = planes3D(MODEL, 'way', built);
  assert.deepEqual(planes.map(row => [row.output, row.name, row.points.length]), [['roof.plane', 'roof', 5]]);
  assert.ok(planes[0].points.every(p => Math.abs(p[2] - 0.07) < 1e-12));
});

test('a line can touch a curved face, an arc run on from any face', () => {
  const model = readSketch3D(['point a 0mm 0mm 0mm', 'point b 10mm 0mm 0mm', 'point c 20mm 9mm 0mm', 'line l1 a b', 'arc k1 a b c']), label = names => offers3D(model, names).relations.map(row => row.label);
  model.items.push({ t: 'link', kind: 'face', name: 'round', is: 'surface', origin: [0, 0, 0], way: [0, 0, 1] }, { t: 'link', kind: 'face', name: 'flat', is: 'plane', origin: [0, 0, 0], way: [0, 0, 1] });
  assert.deepEqual([['l1', 'round'], ['k1', 'round'], ['k1', 'flat'], ['l1', 'flat']].map(names => label(names).includes('Tangent')), [true, true, true, false]);
});

test('a driven size takes a name, keeps it, and loses it when it drives', () => {
  const model = readSketch3D(['point a 0 0 0', 'point b 1 0 0', 'line l1 a b', 'ref distance a b name:gap']), item = model.items.at(-1);
  assert.deepEqual([item.called, item.refs, writeSketch3D(model).at(-1)], ['gap', ['a', 'b'], 'ref distance a b name:gap']);
  assert.match(said3D(model, item), /^gap: a, b/);
  assert.equal(addSize3D(model, { kind: 'dx', refs: ['a', 'b'], driven: true, called: 'gap' }, '', [], freshName3D).problem, 'Another size is called gap.');
  assert.match(addSize3D(model, { kind: 'dx', refs: ['a', 'b'], driven: true, called: '2x' }, '', [], freshName3D).problem, /A name is a letter/);
  assert.equal(writeSketch3D(editSize3D(model, item, '', [], true, 'reach').model).at(-1), 'ref distance a b name:reach');
  assert.equal(writeSketch3D(editSize3D(model, item, '12', [], false).model).at(-1), 'dim distance a b #0');
});
