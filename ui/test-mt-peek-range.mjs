import assert from 'node:assert/strict';
import test from 'node:test';
import { indexSource } from './src/mtSymbols.js';
import { declarationRange, lineSpan } from './src/mtPeekRange.js';

const text = [
  'MT Demo {',
  '  configuration { parameter Length w default 1 m; }',
  '  algorithm {',
  '    let gap = 3 mm;',
  '    module Geometry.Solids.Box plate;',
  '    plate.width = inputs.w;',
  '    plate.height = 20 mm;',
  '    // a comment between',
  '    plate.depth = gap;',
  '    module Geometry.Solids.Box rim { width = 1 m;',
  '      height = 2 m; }',
  '    let long = max(1 m,',
  '      2 m);',
  '  }',
  '}',
].join('\n');
const index = indexSource(text);
const slice = range => text.slice(range.from, range.to);

test('a module peeks as its line and the input lines right under it', () => {
  const range = declarationRange(text, index, index.instances.get('plate'));
  assert.equal(slice(range), '    module Geometry.Solids.Box plate;\n    plate.width = inputs.w;\n    plate.height = 20 mm;');
  assert.deepEqual(lineSpan(text, range), { first: 5, last: 7 });
});

test('a block-form module peeks to its closing brace', () => {
  const range = declarationRange(text, index, index.instances.get('rim'));
  assert.equal(slice(range), '    module Geometry.Solids.Box rim { width = 1 m;\n      height = 2 m; }');
});

test('a let is its line, or all the lines of a statement that runs on', () => {
  assert.equal(slice(declarationRange(text, index, index.lets.get('gap'))), '    let gap = 3 mm;');
  assert.equal(slice(declarationRange(text, index, index.lets.get('long'))), '    let long = max(1 m,\n      2 m);');
});

test('a parameter is its line; nothing declared is null', () => {
  assert.match(slice(declarationRange(text, index, index.parameters.get('w'))), /parameter Length w default 1 m;/);
  assert.equal(declarationRange(text, index, null), null);
});
