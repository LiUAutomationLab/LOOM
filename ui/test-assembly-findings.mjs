import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { collectProblems } from './src/mtProblems.js';
import { indexSource } from './src/mtSymbols.js';

// Audit AS-004 (2026-12-08): the server's assembly check (assembly.mates findings) was worked out and never shown.
test('assembly findings join the Problems list at the module they name', () => {
  const text = 'class A {\n  module Geometry.Assembly.Component cap;\n  module Geometry.Assembly.Component body;\n}\n';
  const index = indexSource(text);
  const problems = collectProblems({ text, index, assemblyFindings: [
    { kind: 'no base', item: 'assembly', detail: 'no part is fixed: ground the base part' },
    { kind: 'free', item: 'cap', detail: 'cap is not connected: mate it to the part it touches' },
  ] }).filter(row => row.source === 'assembly');
  assert.equal(problems.length, 2);
  const cap = problems.find(row => row.kind === 'free');
  assert.equal(cap.severity, 'warning');
  assert.equal(cap.module, 'cap');
  assert.equal(cap.line, 2);
  assert.equal(problems.find(row => row.kind === 'no base').module, '');
});
test('the Browser marks the rows and hands the findings to the workspace', () => {
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8'), workspace = readFileSync(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(tree, /allProblems\.set\(finding\.item, \{ level: 'warning', message: finding\.detail \}\)/);
  assert.match(tree, /'mt-assembly-findings'/);
  assert.match(workspace, /addEventListener\('mt-assembly-findings'/);
  assert.match(workspace, /assemblyFindings: assemblyFindings\.path === sourcePath/);
  assert.ok(tree.indexOf('const [assemblyRecord') < tree.indexOf('const allProblems'), 'the record is read before the problem marks');
});
