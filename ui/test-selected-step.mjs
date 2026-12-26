import assert from 'node:assert/strict';
import test from 'node:test';
import { partStepOf, stepBlock } from './src/selectedStep.js';

// The selected step (selectedStep.js): the block the code view in Split marks, and the part's step for a body picked in an assembly.
const text = [
  'MT Demo {',
  '  steps {',
  '    module Geometry.Points.PointXYZ partOrigin;',
  '    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;',
  '    module Geometry.Solids.Cylinder leg;',
  '      leg.radius = 0.04 m;',
  '      leg.points = [',
  '        partOrigin.point,',
  '        partOrigin.point',
  '      ];',
  '      leg.height = 0.7 m;',
  '    module Geometry.Joints.RigidJoint legUnder;',
  '    legUnder.solid = leg.solid;',
  '',
  '    module Geometry.Operations.AssignMaterial last;',
  '  }',
  '}',
].join('\n');
const lines = (block, source = text) => block.ranges.flatMap(range => source.slice(range.from, range.to).split('\n'));

test('a step block is its module line and the binding lines under it', () => {
  const origin = stepBlock(text, 'partOrigin');
  assert.deepEqual(lines(origin), ['module Geometry.Points.PointXYZ partOrigin;', '    partOrigin.x = 0 m; partOrigin.y = 0 m; partOrigin.z = 0 m;']);
  // a value over several lines inside [ ] stays in the block, and the block ends before the next module
  const leg = lines(stepBlock(text, 'leg'));
  assert.equal(leg[0], 'module Geometry.Solids.Cylinder leg;');
  assert.equal(leg.at(-1), '      leg.height = 0.7 m;');
  assert.equal(leg.length, 7);
  assert.deepEqual(lines(stepBlock(text, 'legUnder')), ['module Geometry.Joints.RigidJoint legUnder;', '    legUnder.solid = leg.solid;']);
  assert.deepEqual(lines(stepBlock(text, 'last')), ['module Geometry.Operations.AssignMaterial last;']);   // no bindings: the module line alone
});

test('a name that is not a step of the text has no block', () => {
  assert.equal(stepBlock(text, 'missing'), null);
  assert.equal(stepBlock(text, 'le'), null);          // not a prefix of leg
  assert.equal(stepBlock(text, 'leg.radius'), null);  // not a name
  assert.equal(stepBlock('', 'leg'), null);
});

test('CRLF text: the block ends before the line break', () => {
  const crlf = text.replace(/\n/g, '\r\n'), block = stepBlock(crlf, 'legUnder');
  assert.equal(crlf.slice(block.ranges[0].from, block.ranges[0].to), 'module Geometry.Joints.RigidJoint legUnder;\r\n    legUnder.solid = leg.solid;');
});

test('a file that keeps its declarations apart from their values: the module line and every binding line, wherever it is', () => {
  const apart = [
    '  steps {',
    '    module Geometry.Solids.PlanarQuadPlate top;',
    '    module Geometry.Assembly.SupportColumns legs;',
    '    module Geometry.Operations.AssignMaterial topWood;',
    '',
    '    top.ax = 0 m; top.ay = 0 m;',
    '    top.thickness = inputs.topThickness;',
    '    legs.nodes = raised.points;',
    'topWood.solid = top.solid; topWood.material = "Oak";',
    '  }',
  ].join('\n');
  const top = stepBlock(apart, 'top');
  assert.equal(apart.slice(top.from, top.to), 'module Geometry.Solids.PlanarQuadPlate top;', 'from-to is the module line, the place scrolled to');
  assert.equal(top.ranges.length, 2);
  assert.deepEqual(lines(top, apart), ['module Geometry.Solids.PlanarQuadPlate top;', 'top.ax = 0 m; top.ay = 0 m;', '    top.thickness = inputs.topThickness;']);
  assert.deepEqual(lines(stepBlock(apart, 'topWood'), apart), ['module Geometry.Operations.AssignMaterial topWood;', 'topWood.solid = top.solid; topWood.material = "Oak";']);
  assert.deepEqual(lines(stepBlock(apart, 'legs'), apart), ['module Geometry.Assembly.SupportColumns legs;', 'legs.nodes = raised.points;']);
});

// a leg of TableAssembly.mt, as /api/library/evaluate gives its call chain (innermost first)
const legChain = [
  { source_path: 'Standard Library/Geometry/06Solids/Cylinder.mt', instance_path: 'make_output.legPart.column', output_port: 'solid' },
  { source_path: 'User Library/Table/Parts/Made/TableLeg.mt', instance_path: 'make_output.legPart', output_port: 'solid' },
  { source_path: 'Standard Library/Geometry/14Joints/RigidJoint.mt', instance_path: 'make_output.leg1Under', output_port: 'solid' },
  { source_path: 'User Library/Table/TableAssembly.mt', instance_path: 'make_output', output_port: 'leg1' },
];

test('a body made inside a part of an assembly names the part file, its step, and the module bringing it in', () => {
  assert.deepEqual(partStepOf(legChain, 'User Library/Table/TableAssembly.mt'), { path: 'User Library/Table/Parts/Made/TableLeg.mt', module: 'column', via: 'legPart' });
  // the top passes through two steps of its part: the one nearest the part's output is named
  const top = [
    { source_path: 'Standard Library/Geometry/06Solids/PlanarQuadPlate.mt', instance_path: 'make_output.topPart.plate', output_port: 'solid' },
    { source_path: 'Standard Library/Geometry/07Operations/AssignMaterial.mt', instance_path: 'make_output.topPart.oak', output_port: 'solid' },
    { source_path: 'User Library/Table/Parts/Made/OakTableTop.mt', instance_path: 'make_output.topPart', output_port: 'solid' },
    { source_path: 'Standard Library/Geometry/14Joints/RigidJoint.mt', instance_path: 'make_output.topOnLegs', output_port: 'solid' },
    { source_path: 'User Library/Table/TableAssembly.mt', instance_path: 'make_output', output_port: 'top' },
  ];
  assert.deepEqual(partStepOf(top, 'User Library/Table/TableAssembly.mt'), { path: 'User Library/Table/Parts/Made/OakTableTop.mt', module: 'oak', via: 'topPart' });
});

test('a body of the open file\'s own steps, or of another file, has no part step', () => {
  const own = [
    { source_path: 'Standard Library/Geometry/06Solids/Cylinder.mt', instance_path: 'make_output.legs', output_port: 'solid' },
    { source_path: 'User Library/Table/SimpleTable.mt', instance_path: 'make_output', output_port: 'legs' },
  ];
  assert.equal(partStepOf(own, 'User Library/Table/SimpleTable.mt'), null);
  assert.equal(partStepOf(legChain, 'User Library/Other.mt'), null);
  assert.equal(partStepOf(undefined, 'User Library/Table/TableAssembly.mt'), null);
});
