import assert from 'node:assert/strict';
import test from 'node:test';
import { BODIES_FOR_NUDGE, declaredRole, drivenTurns, modelKind } from './src/modelKind.js';

const part = 'MT A {\n  descriptor { role Part; usage Template; }\n}';
const assembly = 'MT A {\n  descriptor { role Assembly; usage Template; }\n}';
const plain = 'MT A {\n  descriptor { usage Template; }\n}';

test('a declared role is read from the descriptor', () => {
  assert.equal(declaredRole(part), 'Part');
  assert.equal(declaredRole(assembly), 'Assembly');
  assert.equal(declaredRole(plain), '');
  assert.equal(declaredRole('MT A { descriptor { role Document; } }'), 'Document');
});

test('without a role the kind is read from the modules: joints, ground and components make an assembly', () => {
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Solids.Box'] }).kind, 'Part');
  const joined = modelKind({ source: plain, classes: ['Geometry.Solids.Box', 'Geometry.Joints.RevoluteJoint', 'Geometry.Joints.SliderJoint'] });
  assert.equal(joined.kind, 'Assembly');
  assert.equal(joined.label, 'Assembly · 2 joints');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Joints.Ground'] }).kind, 'Assembly');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Assembly.Component'] }).label, 'Assembly · 1 component');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Joints.ContactSet'] }).kind, 'Part', 'a contact set alone does not connect parts');
});

test('a declared role wins over what the modules say', () => {
  assert.equal(modelKind({ source: part, classes: ['Geometry.Joints.RevoluteJoint'] }).kind, 'Part');
  assert.equal(modelKind({ source: assembly, classes: [] }).kind, 'Assembly');
});

test('the label counts bodies of a part, and a document is a document', () => {
  assert.equal(modelKind({ source: plain, classes: [], bodies: 7 }).label, 'Loose bodies · 7');
  assert.equal(modelKind({ source: plain, classes: [], bodies: 7, names: 1 }).label, 'Part · 7 bodies', 'one list of seven');
  assert.equal(modelKind({ source: part, classes: [], bodies: 7 }).label, 'Part · 7 bodies', 'the file says it is a part');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Weldments.Frame'], bodies: 7 }).label, 'Part · 7 bodies', 'a welded frame');
  assert.equal(modelKind({ source: plain, classes: [], bodies: 2 }).label, 'Part · 2 bodies');
  assert.equal(modelKind({ source: plain, classes: [], bodies: 1 }).label, 'Part');
  assert.equal(modelKind({ source: 'MT D { descriptor { role Document; } }', classes: [] }).label, 'Document');
  assert.equal(modelKind({ source: 'MT D { descriptor { role Declaration; } }', classes: [] }).shown, false);
});

test('the nudge is for many bodies, no connections, and no role saying part', () => {
  assert.equal(modelKind({ source: plain, classes: [], bodies: BODIES_FOR_NUDGE }).nudge, true);
  assert.equal(modelKind({ source: plain, classes: [], bodies: BODIES_FOR_NUDGE - 1 }).nudge, false);
  assert.equal(modelKind({ source: part, classes: [], bodies: 9 }).nudge, false, 'role Part: never asked');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Joints.RigidJoint'], bodies: 9 }).nudge, false);
});

test('the mismatch reminder is for a declared assembly with nothing connecting yet', () => {
  assert.equal(modelKind({ source: assembly, classes: [] }).mismatch, true);
  assert.equal(modelKind({ source: assembly, classes: ['Geometry.Joints.RevoluteJoint'] }).mismatch, false);
  assert.equal(modelKind({ source: plain, classes: [] }).mismatch, false);
});

test('a welded frame, a sheet-metal part or a pipe run has many bodies on purpose: no nudge', () => {
  for (const family of ['Geometry.Weldments.FrameMember', 'Geometry.Weldments.Gusset', 'Geometry.SheetMetal.BaseFlange', 'Geometry.SheetMetal.SheetMetalFlange', 'Geometry.Pipes.PipeRun', 'Geometry.Cables.SplineCable']) {
    const kind = modelKind({ source: plain, classes: ['Geometry.Solids.Box', family], bodies: 9 });
    assert.equal(kind.nudge, false, family);
    assert.equal(kind.kind, 'Part', family);
  }
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Solids.Box', 'Geometry.Solids.Cylinder'], bodies: 9 }).nudge, true, 'plain boxes and cylinders still ask');
});

test('a mate connects parts: an assembly of mated parts is not told nothing connects them', () => {
  for (const mate of ['Geometry.Assembly.MateSolid', 'Geometry.Assembly.MateSolids']) {
    const kind = modelKind({ source: assembly, classes: ['Barrel.Barrel', 'Barrel.Cap', mate] });
    assert.equal(kind.mismatch, false, mate);
    assert.equal(kind.label, 'Assembly · 1 mate', mate);
  }
});

test('a hinge with its mates is one joint: mates and couplings among the joint classes are not counted as joints', () => {
  const joint = name => `Geometry.Joints.${name}`;
  assert.equal(modelKind({ source: assembly, classes: ['RevoluteJoint', 'RevoluteJoint', 'Constrain', 'Constrain', 'JointOrigin'].map(joint) }).label, 'Assembly · 2 joints, 2 mates');
  assert.equal(modelKind({ source: assembly, classes: ['Constrain'].map(joint) }).label, 'Assembly · 1 mate');
  assert.equal(modelKind({ source: assembly, classes: ['RevoluteJoint', 'RevoluteJoint', 'GearCoupling'].map(joint) }).label, 'Assembly · 2 joints');
  assert.equal(modelKind({ source: plain, classes: ['MotionLink'].map(joint) }).kind, 'Assembly');
});

test('a robot arm drawn with rotate steps is not told it has no joints (audit ROB-008)', () => {
  const arm = `MT Arm {
  descriptor { usage Template; }
  inputs { Angle q1 = 0 deg; Angle q2 = 0 deg; Length reach = 1 m; }
  body {
    module Geometry.Operations.RotateSolid ring;
    module Geometry.Operations.RotateSolid link_1;
    module Geometry.Operations.RotateSolid link_2;
    module Geometry.Operations.RotateSolid fixedTurn;
    module Geometry.Solids.Box block;
    ring.angle = inputs.q1; link_1.angle = inputs.q1; link_2.angle = inputs.q2;
    fixedTurn.angle = 90 deg;
    block.angle = inputs.reach;
  }
}`;
  assert.equal(drivenTurns(arm), 2, 'counted by parameter: q1 turns two pieces, the fixed turn and the box are none');
  const kind = modelKind({ source: arm, classes: ['Geometry.Operations.RotateSolid', 'Geometry.Solids.Box'], bodies: 5 });
  assert.equal(kind.turns, 2);
  assert.ok(kind.nudge, 'it is still asked whether it is an assembly, with words that are true');
  assert.equal(modelKind({ source: plain, classes: ['Geometry.Solids.Box'], bodies: 5 }).turns, 0);
});
