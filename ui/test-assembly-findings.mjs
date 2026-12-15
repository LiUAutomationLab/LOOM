import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { collectProblems } from './src/mtProblems.js';
import { indexSource } from './src/mtSymbols.js';
import { unmatedNote } from './src/unmatedParts.js';
import { problemSummary } from './src/browserFilter.js';
import { noComponentsText } from './src/assemblyTree.js';

// Audit AS-004 (2026-12-08): the server's assembly check (assembly.mates findings) was worked out and never shown.
test('assembly findings join the Problems list at the module they name', () => {
  const text = 'class A {\n  module Geometry.Assembly.Component cap;\n  module Geometry.Assembly.Component body;\n}\n';
  const index = indexSource(text);
  const problems = collectProblems({ text, index, assemblyFindings: [
    { kind: 'no base', item: 'assembly', detail: 'no part is fixed: ground the base part' },
    { kind: 'free', item: 'cap', detail: 'cap is not connected: mate it to the part it touches' },
    { kind: 'typed target', item: 'cap', detail: 'cap mates onto coordinates written in the assembly (Pick(...)): give the parent a frame' },
  ] }).filter(row => row.source === 'assembly');
  assert.equal(problems.length, 2);
  const cap = problems.find(row => row.kind === 'typed target');
  assert.doesNotMatch(cap.message, /frame|coordinates|binding/);
  assert.equal(cap.severity, 'warning');
  assert.equal(cap.module, 'cap');
  assert.equal(cap.line, 2);
  const stage = problems.find(row => row.kind === 'not mated');      // GAP-053: one quiet line for a normal stage of the work, with its button
  assert.deepEqual([stage.severity, stage.message, stage.module, stage.fixes[0].label], ['info', '1 part not mated yet: cap', '', 'Mate']);
});
test('parts not mated yet are one quiet line; nothing before there are two parts', () => {
  const free = item => ({ kind: 'free', item, detail: item });
  assert.equal(unmatedNote([]), null);
  assert.equal(unmatedNote([free('a'), { kind: 'placed', item: 'b', detail: 'b' }, { kind: 'no base', item: 'assembly' }]).text, '2 parts not mated yet');
  assert.equal(unmatedNote([{ kind: 'no base', item: 'assembly' }]).fix.label, 'Fix in place');
  assert.equal(unmatedNote([{ kind: 'broken', item: 'mate_1', detail: 'x' }]), null);
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  assert.doesNotMatch(tree, /kind\.mismatch/);
  assert.match(tree, /featureModules\.length \+ componentRows\.length \+ mateRows\.length/, 'GAP-052: the problem filter counts the parts and mates');
  assert.equal(problemSummary(0), 'Nothing has a problem');
  assert.equal(problemSummary(3), '3 with problems');
  assert.equal(noComponentsText({ components: [], mates: [] }, true), 'Loading…', 'GAP-083');
});
test('the Browser marks the rows and hands the findings to the workspace', () => {
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8'), workspace = readFileSync(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(tree, /allProblems\.set\(finding\.item, \{ level: 'warning', message: findingText\(finding\) \}\)/);
  assert.match(tree, /'mt-assembly-findings'/);
  assert.match(workspace, /addEventListener\('mt-assembly-findings'/);
  assert.match(workspace, /assemblyFindings: assemblyFindings\.path === sourcePath/);
  assert.ok(tree.indexOf('const [assemblyRecord') < tree.indexOf('const allProblems'), 'the record is read before the problem marks');
});
