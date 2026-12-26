import test from 'node:test';
import assert from 'node:assert/strict';
import { assemblyTree, fromRecord, isComponent, isMate, loopCounts } from './src/assemblyTree.js';

const pen = [
  { name: 'barrel1', class: 'Pen.Barrel', bindings: {} },
  { name: 'cap1', class: 'Pen.Cap', bindings: {} },
  { name: 'cap1_place_solid', class: 'Geometry.Operations.PlaceSolid', bindings: { solid: 'cap1.solid', dx: '25 mm' } },
  { name: 'mate_solid1', class: 'Geometry.Assembly.MateSolid', bindings: { solid: 'cap1_place_solid.solid', parent: 'barrel1.solid' } },
  { name: 'refill1', class: 'Pen.library.Refill', bindings: {} },
  { name: 'refill2', class: 'Pen.library.Refill', bindings: {} },
  { name: 'hole', class: 'Geometry.Solids.HoleAtPoints', bindings: { solid: 'barrel1.solid' } },
];

test('the parts put in are components; standard geometry tools are not', () => {
  assert.equal(isComponent({ class: 'Pen.Barrel' }), true);
  assert.equal(isComponent({ class: 'Geometry.Assembly.Component' }), true);
  assert.equal(isComponent({ class: 'Geometry.Hardware.IsoFastenerStack' }), true);
  assert.equal(isComponent({ class: 'Geometry.Operations.PlaceSolid' }), false);
  assert.equal(isMate({ class: 'Geometry.Assembly.MateSolid' }), true);
  assert.equal(isMate({ class: 'Geometry.Joints.RigidJoint' }), true);
  assert.equal(isMate({ class: 'Geometry.Joints.JointOrigin' }), false);
});

test('a mate through a placement is read back to its part: cap1 is mated onto barrel1, which stays fixed', () => {
  const tree = assemblyTree(pen);
  assert.deepEqual(tree.components.map(row => [row.module.name, row.state]), [['barrel1', 'fixed'], ['cap1', 'mated'], ['refill1', 'free'], ['refill2', 'free']]);
  assert.deepEqual(tree.mates.map(row => row.label), ['cap1 → barrel1']);
});

test('the parts list counts each part file once with its quantity', () => {
  assert.deepEqual(assemblyTree(pen).partsList.map(row => [row.part, row.count]), [['Barrel', 1], ['Cap', 1], ['Refill', 2]]);
});

test('parts grouped from bodies are listed by the names they were given, and a pattern of one counts its copies', () => {
  const group = (name, label) => ({ name, class: 'Geometry.Assembly.Component', bindings: { solids: `[${name}_body.solid]`, ...(label ? { name: `"${label}"` } : {}) } });
  const tree = assemblyTree([group('base', 'Base plate'), group('brick', 'brick'), group('brick_2', 'brick'), group('lid'),
    { name: 'row', class: 'Geometry.Assembly.ComponentPattern', bindings: { solids: 'lid.parts', count: '4' } }]);
  assert.deepEqual(tree.partsList.map(row => [row.part, row.count]), [['Base plate', 1], ['brick', 2], ['lid', 4]]);
});

test('a part placement is in its component row (AS-014 round 3); other features stay under Features; a ground fixes its part', () => {
  const tree = assemblyTree([...pen, { name: 'ground1', class: 'Geometry.Joints.Ground', bindings: { solid: 'refill1.solid' } }]);
  assert.equal(tree.shown.has('cap1_place_solid'), true);
  assert.equal(tree.components.find(row => row.module.name === 'cap1').placement, 'cap1_place_solid');
  assert.equal(tree.shown.has('hole'), false);
  assert.equal(tree.components.find(row => row.module.name === 'refill1').state, 'fixed');
  assert.ok(tree.mates.some(row => row.label === 'refill1 fixed'));
});

test('a suppressed module is left out', () => {
  const tree = assemblyTree(pen.map(module => module.name === 'refill2' ? { ...module, suppressed: true } : module));
  assert.equal(tree.partsList.find(row => row.part === 'Refill').count, 1);
});

// ChessSet as an assembly: templates go into Components written once inside loops; the board is a grounded Component of a list
const chessSource = `MT ChessSet {
  steps {
    module ChessSet.Parts.Made.Board boardBody;
    module Geometry.Operations.AssignMaterial boardWood; boardWood.solid = boardBody.solid;
    let List<Solid> boardParts = [boardWood.solid];
    module Geometry.Assembly.Component board; board.solids = boardParts; board.grounded = true;
    module ChessSet.Parts.Made.Pawn pawn;
    module ChessSet.Parts.Made.Felt pawnFelt;
    module Geometry.Operations.AssignMaterial whitePawnWood; whitePawnWood.solid = pawn.solid;
    for each i in range(8) {
      module Geometry.Points.PointXYZ whitePawnSquare;
      module Geometry.Assembly.Component whitePawn; whitePawn.solids = [whitePawnWood.solid, pawnFelt.solid]; whitePawn.at = whitePawnSquare.point;
    }
    module Geometry.Assembly.Component whiteKing; whiteKing.solids = [whitePawnWood.solid, pawnFelt.solid]; whiteKing.at = whitePawnSquare.point;
  }
}`;
const lineOf = name => chessSource.split('\n').findIndex(text => new RegExp(String.raw`module \S+ ${name};`).test(text)) + 1;
const chess = [
  { name: 'boardBody', class: 'ChessSet.Parts.Made.Board', bindings: {} },
  { name: 'boardWood', class: 'Geometry.Operations.AssignMaterial', bindings: { solid: 'boardBody.solid' } },
  { name: 'board', class: 'Geometry.Assembly.Component', bindings: { solids: 'boardParts', grounded: 'true' } },
  { name: 'pawn', class: 'ChessSet.Parts.Made.Pawn', bindings: {} },
  { name: 'pawnFelt', class: 'ChessSet.Parts.Made.Felt', bindings: {} },
  { name: 'whitePawnWood', class: 'Geometry.Operations.AssignMaterial', bindings: { solid: 'pawn.solid' } },
  { name: 'whitePawnSquare', class: 'Geometry.Points.PointXYZ', bindings: {} },
  { name: 'whitePawn', class: 'Geometry.Assembly.Component', bindings: { solids: '[whitePawnWood.solid, pawnFelt.solid]', at: 'whitePawnSquare.point' } },
  { name: 'whiteKing', class: 'Geometry.Assembly.Component', bindings: { solids: '[whitePawnWood.solid, pawnFelt.solid]', at: 'whitePawnSquare.point' } },
].map(module => ({ ...module, line: lineOf(module.name) }));

test('a Component holds its parts: the templates are not components of their own, and the loop count shows', () => {
  const tree = assemblyTree(chess, chessSource);
  assert.deepEqual(tree.components.map(row => [row.module.name, row.state, row.note]),
    [['board', 'fixed', 'Board'], ['whitePawn', 'placed', 'Pawn + Felt ×8'], ['whiteKing', 'placed', 'Pawn + Felt']]);
});

test('the parts list counts what is placed, loops included', () => {
  assert.deepEqual(assemblyTree(chess, chessSource).partsList.map(row => [row.part, row.count]), [['Board', 1], ['Felt', 9], ['Pawn', 9]]);
});

test('loop counts multiply for nested loops and stop at the loop end', () => {
  const counts = loopCounts('a\nfor each i in range(8) {\n  b\n  for each j in range(2) {\n    c\n  }\n  d\n}\ne');
  assert.deepEqual([1, 3, 5, 7, 9].map(line => counts[line]), [1, 8, 16, 8, 1]);
});

test('a joint that moves a Component\'s parts mates that Component onto the board that holds its parent', () => {
  const mated = chess.map(module => module.class === 'Geometry.Assembly.Component' && module.name !== 'board' ? { ...module, bindings: { ...module.bindings, at: undefined } } : module)
    .concat([{ name: 'whitePawnOnSquare', class: 'Geometry.Joints.RigidJoint', bindings: { solids: 'whitePawn.parts', parent: 'boardWood.solid' }, line: 0 }]);
  const tree = assemblyTree(mated, chessSource);
  assert.deepEqual(tree.mates.map(row => row.label), ['whitePawn → board']);
  assert.deepEqual(tree.components.map(row => [row.module.name, row.state]), [['board', 'fixed'], ['whitePawn', 'mated'], ['whiteKing', 'free']]);
});

test('the server record becomes the Browser rows: holds, loop counts, mates with their parent, the parts list', () => {
  const record = { components: [{ name: 'board', class: 'Geometry.Assembly.Component', state: 'fixed', count: 1, holds: ['Board'] },
    { name: 'whitePawn', class: 'Geometry.Assembly.Component', state: 'mated', count: 8, holds: ['Felt', 'Pawn'] }, { name: 'gone', class: 'X.Y', state: 'free', count: 1, holds: [] }],
    mates: [{ name: 'whitePawnOnSquare', part: 'whitePawn', parent: 'board', count: 8, target: 'typed', leaves: 'none' }],
    parts_list: [{ part: 'Pawn', class: 'ChessSet.Parts.Made.Pawn', count: 16 }], findings: [{ kind: 'typed target', item: 'whitePawnOnSquare' }] };
  const modules = [{ name: 'board' }, { name: 'whitePawn' }, { name: 'whitePawnOnSquare' }];
  const rows = fromRecord(record, modules);
  assert.deepEqual(rows.components.map(row => [row.module.name, row.state, row.note]), [['board', 'fixed', 'Board'], ['whitePawn', 'mated', 'Felt + Pawn ×8']]);
  assert.deepEqual(rows.mates.map(row => row.label), ['whitePawn → board ×8']);
  assert.deepEqual(rows.partsList.map(row => [row.part, row.count]), [['Pawn', 16]]);
  assert.equal(fromRecord(null, modules), null);
});

test('a part made from another part\'s output is a component too: the cola of the bottle (2026-12-13)', () => {
  const solid = [{ name: 'solid', type: 'Solid' }];
  const bottle = [
    { name: 'glass', class: 'Bottle.Parts.Made.Glass', part: true, bindings: {}, outputs: [...solid, { name: 'inside', type: 'Solid' }] },
    { name: 'cola', class: 'Bottle.Parts.Made.Cola', part: false, bindings: { inside: 'glass.inside', fillHeight: 'inputs.fillHeight' }, outputs: solid },
    { name: 'seal', class: 'Bottle.Parts.Made.Seal', part: true, bindings: {}, outputs: solid },
    { name: 'sealOnLip', class: 'Geometry.Joints.RigidJoint', bindings: { solid: 'seal.solid', parent: 'glass.solid' } },
    { name: 'notch', class: 'Bottle.Parts.Made.Notch', part: false, bindings: { from: 'glass.inside' }, outputs: solid },
    { name: 'cut', class: 'Geometry.Operations.BooleanDifference', bindings: { target: 'glass.solid', tool: 'notch.solid' } },
  ];
  const tree = assemblyTree(bottle, '');
  assert.deepEqual(tree.components.map(row => [row.module.name, row.state]), [['glass', 'fixed'], ['cola', 'in context'], ['seal', 'mated']]);
  assert.deepEqual(tree.partsList.map(row => row.part), ['Cola', 'Glass', 'Seal']);
});
