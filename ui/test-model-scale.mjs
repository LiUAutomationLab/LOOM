import test from 'node:test';
import assert from 'node:assert/strict';
import { INSERT_SIZES, getModelReach, insertLengths, niceBelow, scaledDefault, setModelReach, solidsSize } from './src/modelScale.js';

test('the longest side of everything drawn is the model\'s reach', () => {
  setModelReach({ meshes: [{ bounds: [0, 0, 0, 0.01, 0.01, 0.002] }], curves: [] });
  assert.equal(getModelReach(), 0.01);
  setModelReach({ meshes: [], curves: [{ points: [[0, 0, 0], [0.05, 0.02, 0]] }] });
  assert.equal(getModelReach(), 0.05);
  setModelReach(null);
  assert.equal(getModelReach(), null);
});

test('round numbers are 1, 2 or 5 times a power of ten', () => {
  assert.equal(niceBelow(0.0049), 0.002);
  assert.equal(niceBelow(0.005), 0.005);
  assert.equal(niceBelow(0.0099), 0.005);
  assert.equal(niceBelow(0.01), 0.01);
});

test('a default far bigger than the model is scaled to it; a sensible one is kept', () => {
  assert.equal(scaledDefault(1, 0.01), 0.005);        // a 1 m extrude on a 10 mm plate becomes 5 mm
  assert.equal(scaledDefault(0.002, 0.01), null);     // a 2 mm fillet on it is fine
  assert.equal(scaledDefault(-1, 0.01), -0.005);      // keeps its sign
  assert.equal(scaledDefault(1, null), 0.05);         // nothing drawn yet: measured against 100 mm
  assert.equal(scaledDefault(0.05, null), null);
  assert.equal(scaledDefault(1, 3), null);            // a big model keeps big defaults
});

test('the overall size is read from the exact bounds of the solids, not the display mesh that falls short of curved faces', () => {
  const cylinder = { bounds: [-0.02, -0.02, 0, 0.02, 0.02, 0.08], vertices: [[-0.02, 0, 0], [0.0199, 0, 0.07995]] };   // mesh short of the top
  const plate = { bounds: [-0.07, -0.02, 0, 0.07, 0.02, 0.01], vertices: [] };
  const size = solidsSize([cylinder, plate]);
  [0.14, 0.04, 0.08].forEach((want, i) => assert.ok(Math.abs(size[i] - want) < 1e-12, `${size[i]} vs ${want}`));
  assert.deepEqual(solidsSize([{ vertices: [[0, 0, 0], [1, 2, 3]] }]), [1, 2, 3]);   // no bounds: measured by its vertices
  assert.equal(solidsSize([]), null);
  assert.equal(solidsSize(undefined), null);
});

test('a new box, circle or surface starts at millimetre sizes, not its metre class default (audit 2026-11-21, fix 4)', () => {
  const box = [{ name: 'sizeX', metres: 1 }, { name: 'sizeY', metres: 1 }, { name: 'sizeZ', metres: 1 }];
  assert.deepEqual(insertLengths('Geometry.Solids.Box', box, null), { sizeX: 0.05, sizeY: 0.05, sizeZ: 0.05 });
  assert.deepEqual(insertLengths('Geometry.Solids.Box', box, 3), { sizeX: 0.05, sizeY: 0.05, sizeZ: 0.05 });   // a big model: still 50 mm, not 1 m
  assert.deepEqual(insertLengths('Geometry.Profiles.CircleProfile', [{ name: 'radius', metres: 0.5 }], null), { radius: 0.01 });
  const saddle = insertLengths('Geometry.Surfaces.SaddleSurface', [{ name: 'width', metres: 20 }, { name: 'depth', metres: 20 }, { name: 'elevation', metres: 8 }, { name: 'rise', metres: 4 }], 2);
  assert.deepEqual(saddle, { width: 0.2, depth: 0.2, elevation: 0.08, rise: 0.04 });
  assert.equal(INSERT_SIZES.RectangularPatch.width, 0.08);
});

test('the sizes of one class shrink together on a small model, so their proportions hold', () => {
  const torus = insertLengths('Geometry.Solids.Torus', [{ name: 'majorRadius', metres: 0.3 }, { name: 'minorRadius', metres: 0.02 }], 0.01);   // a 10 mm model
  assert.ok(torus.minorRadius < torus.majorRadius, JSON.stringify(torus));
  assert.equal(torus.majorRadius, 0.005);
  assert.equal(torus.minorRadius, 0.001);
});

test('other classes keep the scaling to the model; joint limits and stock lengths are left at their class default', () => {
  assert.deepEqual(insertLengths('Geometry.Operations.FilletEdges', [{ name: 'radius', metres: 0.005 }], null), { radius: null });
  assert.deepEqual(insertLengths('Geometry.Pipes.RouteStation', [{ name: 'distance', metres: 0.5 }], null), { distance: 0.05 });
  assert.deepEqual(insertLengths('Geometry.Joints.SliderJoint', [{ name: 'offsetMin', metres: -1000 }, { name: 'offsetMax', metres: 1000 }], null), {});
  assert.deepEqual(insertLengths('Geometry.Weldments.StructuralMember', [{ name: 'stockLength', metres: 6 }, { name: 'width', metres: 0.04 }], null), { width: null });
});

test('a ladder keeps its size beside a small model (audit TR-030)', () => {
  assert.deepEqual(insertLengths('Geometry.Weldments.Ladder', [{ name: 'height', metres: 3 }], 0.2), { height: null });
  assert.notEqual(insertLengths('Geometry.Solids.RectBeam', [{ name: 'height', metres: 3 }], 0.2).height, null);
});
