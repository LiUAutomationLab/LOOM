// Audit AS-030 (2026-12-08): graphics-only (lightweight) components. The Browser's component menu marks one graphics only or resolves it
// (component.lightweight, kept as `lightweight [..]` in the file), and its row says so. The build side is tests/test_audit_as030_lightweight.py.
// Run: node test-lightweight-components.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');

test('the component menu toggles graphics only and resolve', () => {
  assert.match(tree, /moduleTools\.run\('component\.lightweight', \{ name, lightweight: !lightweight\.includes\(name\) \}\)/);
  assert.match(tree, /'Resolve \(build again\)' : 'Graphics only \(lightweight\)'/);
});

test('a graphics-only component says so on its row', () => {
  assert.match(tree, /const lightweight = moduleTools\?\.document\?\.lightweight \|\| \[\]/);
  assert.match(tree, /`\$\{note\} · graphics only`/);
  assert.equal((tree.match(/withLight\(row\.module\.name, row\.note \|\| classWords\(row\.module\.class\)\)/g) || []).length, 2);   // plain and sub-assembly rows
});
