// Audit AS-030 (2026-12-08): graphics-only (lightweight) components. The Browser's component menu marks one graphics only or resolves it
// (component.lightweight, kept as `lightweight [..]` in the file), and its row says so. The build side is tests/test_audit_as030_lightweight.py.
// Run: node test-lightweight-components.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sectionMenu } from './src/browserRowMenus.js';
import { readSource } from './testSource.mjs';

const tree = readSource(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');

test('the component menu toggles graphics only and resolve', () => {
  assert.match(tree, /moduleTools\.run\('component\.lightweight', \{ name, lightweight: !lightweight\.includes\(name\) \}\)/);
  assert.match(tree, /'Resolve \(build again\)' : 'Graphics only \(lightweight\)'/);
});

test('a graphics-only component says so on its row', () => {
  assert.match(tree, /const lightweight = moduleTools\?\.document\?\.lightweight \|\| \[\]/);
  assert.match(tree, /lightweight\.includes\(name\) && 'graphics only'/);
  assert.match(tree, /withLight\(module\.name, row\.note \|\| classWords\(module\.class\)\)/);   // one row for a part and a sub-assembly
});

test('the Components list marks or resolves all parts at once (AS-149)', () => {
  const items = lightweight => sectionMenu('components', { hasModel: true, parts: ['a', 'b'], lightweight }).filter(item => item.do === 'partsLight').map(item => [item.arg, Boolean(item.disabled)]);
  assert.deepEqual(items([]), [[true, false], [false, true]]);
  assert.deepEqual(items(['a', 'b']), [[true, true], [false, false]]);
});
