// "Open part in new tab" in the 3D view's right-click menu: which part file a clicked body comes from.
// Run: node test-part-of-output.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { partFromChain, partOfOutput } from './src/partOfOutput.js';

const read = path => readFileSync(new URL(`../model_library/${path}`, import.meta.url), 'utf8');
const check = (path, label, expected) => assert.equal(partOfOutput(read(path), label, path), expected, `${path}: ${label}`);

// a placed part of the wing beam (tracked in the repo): Nose_P0001_1.solid = part_Nose_P0001.solid
check('User Library/WingBeamStepOnly/WingBeamStepOnly.mt', 'Nose_P0001_1', 'User Library/WingBeamStepOnly/stepparts/Nose_P0001_WingBeamStepOnly.mt');
check('User Library/WingBeamStepOnly/WingBeamStepOnly.mt', 'Bracket_M0007_2', 'User Library/WingBeamStepOnly/stepparts/Bracket_M0007_WingBeamStepOnly.mt');
// a fastener: a list output read straight from a module (`output ... source algorithm.part_Fasteners.X`), clicked as item 3
const step = 'User Library/WingBeamStepOnly/WingBeamStepOnly.mt', fastener = /output\s+List<Solid>\s+(Fastener_\w+)\s+source\s+algorithm\.part_Fasteners/.exec(read(step))?.[1];
if (fastener) check(step, `${fastener} 3`, 'User Library/WingBeamStepOnly/fasteners/Fasteners_WingBeamStepOnly.mt');
// GamingSet: each body is item n of a placed list built with `let` and `append` from the desk, chair and cabinet parts
check('User Library/GamingSet/GamingSetup.mt', 'desk 0', 'User Library/GamingSet/GamingDesk.mt');
check('User Library/GamingSet/GamingSetup.mt', 'chair 12', 'User Library/GamingSet/GamingChair.mt');
check('User Library/GamingSet/GamingSetup.mt', 'cabinet 4', 'User Library/GamingSet/GamingCabinet.mt');

// a list filled item by item with append (as ChessSet was before it became an assembly): every body opened the first item's part
const set = `MT Set {
  methodSignature { output List<Solid> white source algorithm.white; }
  algorithm {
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
  methodSignature { output List<Solid> things source algorithm.placed.placed; }
  algorithm {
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
const chain = [{ source_path: 'Standard Library/Geometry/06Solids/RevolveProfile.mt' }, { source_path: 'User Library/ChessSet/library/Pawn.mt' },
  { source_path: 'Standard Library/Geometry/07Operations/AssignMaterial.mt' }, { source_path: 'User Library/ChessSet/ChessSet.mt' }];
assert.equal(partFromChain(chain, 'User Library/ChessSet/ChessSet.mt'), 'User Library/ChessSet/library/Pawn.mt');
assert.equal(partFromChain(chain, 'User Library/Other/Other.mt'), '');            // another project's files are not this model's parts
assert.equal(partFromChain(chain.slice(0, 1), 'User Library/ChessSet/ChessSet.mt'), '');
assert.equal(partFromChain(undefined, 'User Library/ChessSet/ChessSet.mt'), '');
console.log('partOfOutput: ok');
