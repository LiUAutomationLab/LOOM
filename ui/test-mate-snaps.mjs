// The middle of a face, its holes, corners and side middles as places a mate's click lands on (gap audit AS-066, 2026-12-13).
import test from 'node:test';
import assert from 'node:assert/strict';
import { mateRowUnused, withMateTarget } from './src/matePicks.js';
import { mateFreedom } from './src/mateFreedom.js';
import { missingRequired, nextPickField } from './src/moduleCommands.js';
import { facePoints, mateSnapFor, nearestSnap, originPlaces } from './src/mateSnaps.js';

const ring = points => points.map((a, i) => ({ a, b: points[(i + 1) % points.length] }));
const circle = (x, y, r, n = 32) => Array.from({ length: n }, (_, i) => [x + r * Math.cos(-2 * Math.PI * i / n), y + r * Math.sin(-2 * Math.PI * i / n), 0]);
const near = (a, b) => a.every((c, i) => Math.abs(c - b[i]) < 1e-9);

test('a plate with a hole: its middle is the outline\'s, not moved by the hole', () => {
  const points = facePoints([...ring([[0, 0, 0], [0.1, 0, 0], [0.1, 0.06, 0], [0, 0.06, 0]]), ...ring(circle(0.02, 0.02, 0.005))]);
  assert.ok(near(points[0].at, [0.05, 0.03, 0]));
  assert.ok(near(points.find(p => p.kind === 'hole').at, [0.02, 0.02, 0]));
  assert.equal(points.filter(p => p.kind === 'corner').length, 4);
  assert.equal(points.filter(p => p.kind === 'middle').length, 4);
  assert.ok(points.some(p => p.kind === 'middle' && near(p.at, [0.05, 0, 0])));
});

test('a side cut in pieces by the mesh is one side', () => {
  const points = facePoints(ring([[0, 0, 0], [0.03, 0, 0], [0.1, 0, 0], [0.1, 0.06, 0], [0, 0.06, 0]]));
  assert.equal(points.filter(p => p.kind === 'corner').length, 4);
  assert.ok(points.some(p => p.kind === 'middle' && near(p.at, [0.05, 0, 0])));
});

test('a round end has one point, its middle', () => {
  assert.deepEqual(facePoints(ring(circle(0.1, 0.1, 0.02))).map(p => p.kind), ['centre']);
});

test('only a point close to the cursor is taken', () => {
  const points = [{ kind: 'centre', at: [0, 0, 0] }, { kind: 'corner', at: [1, 0, 0] }];
  assert.equal(nearestSnap(points, at => Math.abs(at[0] - 0.9) * 100).kind, 'corner');
  assert.equal(nearestSnap(points, at => Math.abs(at[0] - 0.5) * 100), null);
});

test('mates and joints snap, other point rows keep their own rule', () => {
  assert.equal(mateSnapFor('Geometry.Joints.RigidJoint', 'fromPoint'), 'mate');
  assert.equal(mateSnapFor('Geometry.Joints.Constrain', 'toPoint'), 'mate');
  assert.equal(mateSnapFor('Geometry.Solids.Box', 'corner'), null);
});

const C = 'Geometry.Joints.Constrain';
test('the Constrain panel shows the rows of its mate type', () => {
  assert.equal(mateRowUnused(C, 'angle', { kind: '"concentric"' }), true);
  assert.equal(mateRowUnused(C, 'lockTurn', { kind: '"concentric"' }), false);
  assert.equal(mateRowUnused(C, 'about', { kind: '"angle"' }), false);
  assert.equal(mateRowUnused(C, 'maxDistance', { kind: '"limitDistance"' }), false);
  assert.equal(mateRowUnused('Geometry.Assembly.MateSolid', 'solids', { solids: '[]' }), true);      // only a part of a group moves others along
  assert.equal(mateRowUnused('Geometry.Assembly.MateSolid', 'solids', { solids: '[a.solid, b.solid]' }), false);
  assert.equal(mateRowUnused(C, 'distance', { kind: '"coincident"', distance: '3 mm' }), false, 'a value in the file stays in sight');
  assert.equal(mateRowUnused(C, 'angle', { kind: 'inputs.kind' }), false, 'a type read from elsewhere hides nothing');
});

test('a part, a plane or an axis answers the target', () => {
  const info = withMateTarget(C, { parameters: [{ name: 'solid', type: 'Solid', required: true }, { name: 'fromPoint', type: 'Point', required: true }, { name: 'parent', type: 'Solid' },
    { name: 'toPoint', type: 'Point' }, { name: 'toPlane', type: 'Plane' }, { name: 'toLine', type: 'Line' }] });
  const done = { solid: 'a.solid', fromPoint: 'Pick(0, 0, 0)' };
  assert.deepEqual(missingRequired(info, done), ['parent', 'toPoint']);
  assert.deepEqual(missingRequired(info, { ...done, toPlane: 'Origin.XY' }), []);
  assert.equal(nextPickField(info.parameters, done, 'fromPoint', C).name, 'toPoint');
  assert.equal(nextPickField(info.parameters, { ...done, toLine: 'Origin.Z' }, 'fromPoint', C), null);
});

test('a locked turn leaves one slide', () => {
  assert.equal(mateFreedom({ class: C, bindings: { kind: '"concentric"', lockTurn: 'true' } }).text, '1 DOF left: slides along the shared axis');
});

test('the joint origins of a body are places with their own axis; pipe ports are not', () => {
  const ports = [{ kind: 'joint', name: 'seat', position: [0.01, 0.02, 0.03], direction: [0, 0, 1] }, { kind: 'pipe', name: 'in', position: [0, 0, 0], direction: [1, 0, 0] }];
  assert.deepEqual(originPlaces(ports, ([x, y, z]) => [x, z, -y]), [{ kind: 'origin', name: 'seat', at: [0.01, 0.03, -0.02], way: [0, 0, 1] }]);
  assert.deepEqual(originPlaces(undefined), []);
});
