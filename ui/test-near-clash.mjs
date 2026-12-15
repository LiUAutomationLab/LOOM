// The notice after a mate that runs a part into another one (GAP-075).
import test from 'node:test';
import assert from 'node:assert/strict';
import { asksForClash, clashNotice } from './src/nearClash.js';

test('only a tool that puts a part somewhere asks', () => {
  assert.ok(asksForClash('Geometry.Joints.Constrain') && asksForClash('Geometry.Assembly.MateSolid') && asksForClash('Geometry.Joints.RevoluteJoint'));
  assert.ok(!asksForClash('Geometry.Solids.Box') && !asksForClash('Geometry.Joints.JointOrigin'));
});

test('a frame member asks, and the notice says how to stop it there', () => {
  assert.ok(asksForClash('Geometry.Weldments.StructuralMember') && !asksForClash('Geometry.Weldments.WeldBeadAtFaces'));
  assert.equal(clashNotice({ module: 'bar', say: 'Add it to Fit between of the member, so its ends stop there.', rows: [{ a: 'bar', b: 'rails[0]', overlap_m3: 5.412e-6 }] }).message,
    'bar runs into rails[0] (5.41 cm³). Add it to Fit between of the member, so its ends stop there.');
});

test('the notice names the parts and how much', () => {
  assert.equal(clashNotice({ rows: [] }), null);
  assert.equal(clashNotice({ module: 'm1', rows: [{ a: 'shaft', b: 'plate', overlap_m3: 1.963e-6 }] }).message, 'shaft runs into plate (1.96 cm³).');
  assert.equal(clashNotice({ module: 'm1', rows: ['a', 'b', 'c'].map(b => ({ a: 'pin', b, overlap_m3: 1e-8 })) }).message, 'pin runs into a, b and 1 more (30 mm³).');
});
