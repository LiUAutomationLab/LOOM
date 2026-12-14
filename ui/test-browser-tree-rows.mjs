// The Browser's Reference section blanked the whole Studio (2026-12-01, React error #31): `referenceModules.map(moduleRow)` handed
// moduleRow(module, note, tag) the map's index as the note and the whole module array as the tag, which React cannot render.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');

test('moduleRow is never handed to .map directly (the index and the array would become its note and tag)', () => {
  assert.deepEqual(source.match(/\.map\(\s*moduleRow\s*\)/g) || [], []);
});

test('moduleRow drops a note or tag that is not a string', () => {
  assert.match(source, /const moduleRow = \(module, note, tag, nest = null\) => \{ if \(typeof tag !== 'string'\) tag = undefined; if \(typeof note !== 'string'\) note = undefined; if \(!nest \|\| typeof nest !== 'object' \|\| !nest\.sketch\) nest = null;/);
});
