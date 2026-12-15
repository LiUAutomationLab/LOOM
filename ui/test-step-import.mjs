// The doors of the STEP import (gap audit AS-156, AS-159): the part files as the Studio gives them, and which parts Convert works on.
import assert from 'node:assert/strict';
globalThis.window ??= { addEventListener() {}, dispatchEvent() {} };
const { convertible, onePartImport } = await import('./src/convertPart.js');
const { partRows } = await import('./src/chat/stepRebuild.js');

assert.deepEqual(partRows({ part_files: [{ name: 'Faste_M6', original: 'Fäste "M6"', source_path: 'User Library/Bro/stepparts/Faste_M6.mt' }] }),
  [{ slug: 'Faste_M6', original: 'Fäste "M6"', path: 'User Library/Bro/stepparts/Faste_M6.mt' }]);
assert.deepEqual(partRows({}), []);

assert.ok(convertible('User Library/Bro/stepparts/Pin.mt'));
assert.ok(!convertible('User Library/Bro/stepparts/Fasteners_Bro.mt'));
assert.ok(!convertible('User Library/Bro/assemblies/Pair.mt'));      // a level of the file, not a part

// a file of one part is the project's own file, which reads the exact body itself
const source = 'module Geometry.Import.ImportStep body;\nbody.path = "User Library/Bracket/reference/Bracket.step";';
assert.equal(onePartImport('User Library/Bracket/Bracket.mt', source), 'User Library/Bracket/Bracket.mt');
assert.equal(onePartImport('User Library/Bracket/Other.mt', source), '');
assert.equal(onePartImport('User Library/Bracket/Bracket.mt', 'module Geometry.Solids.Box box;'), '');
console.log('step import: ok');
