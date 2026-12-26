// "Open in new tab" in the 3D view's right-click menu: which part file a clicked body comes from.
// Run: node test-part-of-output.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { partFromChain, partOfBody, partOfModule, partOfOutput } from './src/partOfOutput.js';

const read = path => readFileSync(new URL(`../model_library/${path}`, import.meta.url), 'utf8');
const check = (path, label, expected) => assert.equal(partOfOutput(read(path), label, path), expected, `${path}: ${label}`);

// an assembly as the STEP import writes it: a placed part is a moved copy, part_Nose the module that reads its file
const imported = `MT Beam { outputs {
    output Solid Nose_1 source steps.Nose_1.solid;
    output Solid Bracket_2 source steps.Bracket_2.solid;
    output List<Solid> Fastener_CY3 source steps.part_Fasteners.Fastener_CY3;
  }
  steps {
    module Beam.stepparts.Bracket part_Bracket;
    module Beam.stepparts.Nose part_Nose;
    module Beam.fasteners.Fasteners part_Fasteners;
    module Geometry.Operations.TranslateSolid Nose_1;
    Nose_1.solid = part_Nose.solid;
    module Geometry.Operations.TranslateSolid Bracket_2;
    Bracket_2.solid = part_Bracket.solid;
  } }`, beam = label => partOfOutput(imported, label, 'User Library/Beam/Beam.mt');
assert.equal(beam('Nose_1'), 'User Library/Beam/stepparts/Nose.mt');
assert.equal(beam('Bracket_2'), 'User Library/Beam/stepparts/Bracket.mt');
assert.equal(beam('Fastener_CY3 3'), 'User Library/Beam/fasteners/Fasteners.mt');   // a list output read straight from a module, clicked as item 3
// GamingSet: each body is item n of a placed list built with `let` and `append` from the desk, chair and cabinet parts
check('User Library/GamingSet/GamingSetup.mt', 'desk 0', 'User Library/GamingSet/Parts/Bought/GamingDesk.mt');
check('User Library/GamingSet/GamingSetup.mt', 'chair 12', 'User Library/GamingSet/Parts/Bought/GamingChair.mt');
check('User Library/GamingSet/GamingSetup.mt', 'cabinet 4', 'User Library/GamingSet/Parts/Bought/GamingCabinet.mt');

// a list filled item by item with append (as ChessSet was before it became an assembly): every body opened the first item's part
const set = `MT Set {
  outputs { output List<Solid> white source steps.white; }
  steps {
    module Chess.library.Rook rookShape;
    module Chess.library.Pawn pawnShape;
    module Chess.library.Knight knightShape;
    let List<Solid> white = [];
    module Geometry.Operations.TranslateSolid whiteRook0; whiteRook0.solid = rookShape.solid;
    append whiteRook0.solid to white;
    module Geometry.Operations.TranslateSolid whitePawn0; whitePawn0.solid = pawnShape.solid;
    append whitePawn0.solid to white;
    module Geometry.Operations.TranslateSolid whiteKnight1; whiteKnight1.solid = knightShape.solid;
    append whiteKnight1.solid to white;
  }
}`, setPath = 'User Library/Chess/Set.mt';
assert.equal(partOfOutput(set, 'white 0', setPath), 'User Library/Chess/library/Rook.mt');
assert.equal(partOfOutput(set, 'white 1', setPath), 'User Library/Chess/library/Pawn.mt');
assert.equal(partOfOutput(set, 'white 2', setPath), 'User Library/Chess/library/Knight.mt');
assert.equal(partOfOutput(set, 'white 9', setPath), 'User Library/Chess/library/Rook.mt');   // past the written items: the whole list, as before
// filled in a loop, the written order is not the list's order: the number is not trusted (the call chain answers in the app)
const looped = set.replace('    append whitePawn0.solid to white;', '    for each i in range(8) {\n      append whitePawn0.solid to white;\n    }');
assert.equal(partOfOutput(looped, 'white 2', setPath), 'User Library/Chess/library/Rook.mt');

// small cases: an output named after a different module, comments, and a standard class that is not a part
const src = `MT A {
  outputs { output List<Solid> things source steps.placed.placed; }
  steps {
    module Proj.Wheel wheel;   // the part
    module Proj.Frame thing;   // shares no name with the output on purpose
    module Geometry.Operations.PlaceSolids placed;
    let List<Solid> parts = [wheel.rim, wheel.hub];
    placed.solids = parts;
    module Geometry.Solids.Box box;
  }
}`;
assert.equal(partOfOutput(src, 'things 1', 'User Library/Proj/A.mt'), 'User Library/Proj/Wheel.mt');
assert.equal(partOfOutput(src, 'box', 'User Library/Proj/A.mt'), '');
assert.equal(partOfOutput(src, 'things 1', 'Standard Library/Geometry/A.mt'), '');
assert.equal(partOfOutput('', 'things', 'User Library/Proj/A.mt'), '');
// the call chain, when the build gives it: the outermost file of the project other than the open model (exact inside loops)
const chain = [{ source_path: 'Standard Library/Geometry/06Solids/RevolveProfile.mt' }, { source_path: 'User Library/ChessSet/Parts/Made/Pawn.mt' },
  { source_path: 'Standard Library/Geometry/07Operations/AssignMaterial.mt' }, { source_path: 'User Library/ChessSet/ChessSet.mt' }];
assert.equal(partFromChain(chain, 'User Library/ChessSet/ChessSet.mt'), 'User Library/ChessSet/Parts/Made/Pawn.mt');
assert.equal(partFromChain(chain, 'User Library/Other/Other.mt'), '');            // another project's files are not this model's parts
assert.equal(partFromChain(chain.slice(0, 1), 'User Library/ChessSet/ChessSet.mt'), '');
assert.equal(partFromChain(undefined, 'User Library/ChessSet/ChessSet.mt'), '');
// bug report 20261213-b7e1ffe6: eyes cut into the knight in the assembly; "Open in new tab" opened the felt pad under it
const cutKnight = `MT ChessSet { outputs { output List<Solid> white source steps.white; output List<Solid> felts source steps.felts; } steps {
  module ChessSet.Parts.Made.KnightCarved knightCarved; module ChessSet.Parts.Made.Felt pieceFelt;
  module Geometry.Solids.Sphere eye; eye.radius = 2 mm;
  module Geometry.Boolean.BooleanDifference knightEyes; knightEyes.tool = eye.solid; knightEyes.target = knightCarved.solid;
  module Geometry.Operations.AssignMaterial knightWood; knightWood.solid = knightEyes.solid;
  module Geometry.Solids.Box plate; plate.sizeX = 10 mm;
  module Geometry.Boolean.BooleanDifference plateCut; plateCut.target = plate.solid; plateCut.tool = knightCarved.solid;
  let List<Solid> white = []; let List<Solid> felts = [];
  for each i in [0, 1] { module Geometry.Assembly.Component whiteKnight; whiteKnight.solids = [knightWood.solid, pieceFelt.solid];
    module Geometry.Joints.RigidJoint onSquare; onSquare.solids = whiteKnight.parts; append onSquare.solids[0] to white; append onSquare.solids[1] to felts; } } }`;
const chessPath = 'User Library/ChessSet/ChessSet.mt', standard = 'Standard Library/Geometry/X.mt';
const madeBy = (...names) => [...names.map(name => ({ instance_path: `make_output.${name}`, output_port: 'solid', source_path: standard })), { instance_path: 'make_output', output_port: 'white', source_path: chessPath }];
const body = (chain, label = 'white 0') => partOfBody({ chain, source: cutKnight, label, libraryPath: chessPath });
assert.equal(body(madeBy('knightEyes', 'knightWood', 'each_i[0].whiteKnight', 'each_i[0].onSquare')), 'User Library/ChessSet/Parts/Made/KnightCarved.mt');
assert.equal(body([{ instance_path: 'make_output.pieceFelt', output_port: 'solid', source_path: 'User Library/ChessSet/Parts/Made/Felt.mt' }, ...madeBy('each_i[0].onSquare')], 'felts 0'), 'User Library/ChessSet/Parts/Made/Felt.mt');
assert.equal(body(madeBy('plateCut')), '');   // made in this file: the part it was cut with is not its part
assert.equal(partOfModule(cutKnight, 'whiteKnight', chessPath), 'User Library/ChessSet/Parts/Made/KnightCarved.mt');   // Open part on the component's row
assert.equal(partOfModule(cutKnight, 'nothing', chessPath), '');
console.log('partOfOutput: ok');

// a question about a clicked body names the sub-assembly it comes from
{
  const { askedAbout } = await import('./src/partOfOutput.js');
  const file = 'User Library/Chair/Assemblies/Backrest.mt';
  assert.equal(askedAbout([{ label: 'lumbarKnob', file }]), 'lumbarKnob, from Backrest');
  assert.equal(askedAbout([{ label: 'Backrest', file }]), 'Backrest');
  assert.equal(askedAbout([{ label: 'box', file: '' }]), 'box');
  assert.equal(askedAbout([{ label: 'a', file }, { label: 'b', file }]), '2 selected bodies (a, b), from Backrest');
}
