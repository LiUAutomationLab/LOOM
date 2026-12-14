import assert from 'node:assert/strict';
import test from 'node:test';

// Only the pure rules: the CodeMirror plugin needs a browser. Importing the module pulls CodeMirror in, which is fine in node.
const { indentLevels, bracketDepths } = await import('./src/editorGuides.js');

test('indent levels count two-space steps, and blank lines take the smaller level around them', () => {
  assert.deepEqual(indentLevels(['a {', '  b {', '    c;', '', '  }', '}']), [0, 1, 2, 1, 1, 0]);
  assert.deepEqual(indentLevels(['a', '', 'b']), [0, 0, 0]);
  assert.deepEqual(indentLevels(['', '  x', '']), [0, 1, 0]);
  assert.deepEqual(indentLevels([]), []);
});

test('brackets get a depth, and an opening and closing bracket share it', () => {
  const found = bracketDepths('a(b[c]{d})');
  assert.deepEqual(found.map(item => [item.pos, item.depth]), [[1, 0], [3, 1], [5, 1], [6, 1], [8, 1], [9, 0]]);
});

test('brackets inside strings and // comments are ignored; a stray closer stays at depth 0', () => {
  assert.deepEqual(bracketDepths('x "(" y // (').length, 0);
  assert.deepEqual(bracketDepths('f(\n// )\n)').map(item => item.pos), [1, 8]);
  assert.deepEqual(bracketDepths(') (').map(item => item.depth), [0, 0]);
});

test('an escaped quote does not end a string', () => {
  assert.deepEqual(bracketDepths('"a\\"(" (').map(item => item.pos), [7]);
});
