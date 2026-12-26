import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addUnit } from './src/documents/addUnit.js';
import { unitParts } from './src/documents/tableLayout.js';
import { figureWhy } from './src/documents/pageKinds.js';
import { forgetPath, goneNotice, isGone, PATH_KEY } from './src/documents/remembered.js';
import { pressable } from './src/documents/keyboard.js';

// Fixes from the Documents audit of 2026-12-18 (docs/audits/DOCUMENTS_AUDIT_2026-12-18.md): DOC-047, 051, 052, 056, 060, 074.
const SOURCE = `MT Spec {
  document {
    section "3 Results" {
      table T-1 "Sizes" {
        columns "Size", "Note";
        row "M6", "c";
        row "M5", "a; b";
      }
    }
    section "4 Torque" {
      clause 4.1 "4.1 Tight" { paragraph "x"; }
      paragraph "Between.";
    }
    section "5 Empty" {
      paragraph "Nothing numbered.";
    }
  }
}
`;
const line = text => SOURCE.split('\n').findIndex(row => row.includes(text)) + 1;

test('DOC-051: Add Column keeps a quoted cell that holds a semicolon whole', () => {
  const made = addUnit(SOURCE, 'column', line('table T-1'));
  assert.match(made.text, /columns "Size", "Note", "New column";/);
  assert.match(made.text, /row "M6", "c", "";/);
  assert.match(made.text, /row "M5", "a; b", "";/);
  assert.doesNotMatch(made.text, /"a, ""/);
  assert.equal(made.text.slice(made.from, made.to), 'New column');
});

test('DOC-051: Add Row goes after the last row even when that row holds a semicolon in quotes', () => {
  const made = addUnit(SOURCE, 'row', line('table T-1'));
  assert.match(made.text, /row "M5", "a; b";\n {8}row "…", "";\n {6}\}/);
  assert.equal(made.text.slice(made.from, made.to), '…');
});

test('DOC-051: a table without columns counts its cells from the last row, past a quoted semicolon', () => {
  const bare = SOURCE.replace('        columns "Size", "Note";\n', '');
  const made = addUnit(bare, 'row', bare.split('\n').findIndex(row => row.includes('table T-1')) + 1);
  assert.match(made.text, /row "M5", "a; b";\n {8}row "…", "";/);
});

test('DOC-052: Add Clause in "4 Torque" (holding 4.1) writes 4.2 inside it', () => {
  const made = addUnit(SOURCE, 'clause', line('section "4 Torque"'));
  assert.match(made.text, /paragraph "Between.";\n {6}clause 4\.2 "4\.2 …" \{\n {8}paragraph "…";\n {6}\}\n {4}\}/);
  assert.doesNotMatch(made.text, /clause 6/);
});

test('DOC-052: the first clause of a numbered section is .1; a clause added outside a section still takes the next top number', () => {
  assert.match(addUnit(SOURCE, 'clause', line('section "5 Empty"')).text, /clause 5\.1 "5\.1 …"/);
  assert.match(addUnit(SOURCE, 'clause').text, /clause 6 "6 …"/);
  const deeper = SOURCE.replace('clause 4.1 "4.1 Tight" { paragraph "x"; }', 'clause 4.1 "4.1 Tight" { paragraph "x"; }\n      clause 4.7 "Loose" { paragraph "y"; }');
  assert.match(addUnit(deeper, 'clause', deeper.split('\n').findIndex(row => row.includes('section "4 Torque"')) + 1).text, /clause 4\.8 "4\.8 …"/);
});

test('DOC-047: a heading is split at its unit, so a caps look leaves mA alone', () => {
  assert.deepEqual(unitParts('Measured [mA]'), [{ text: 'Measured ' }, { text: '[mA]', unit: true }]);
  assert.deepEqual(unitParts('Size'), [{ text: 'Size' }]);
  assert.deepEqual(unitParts('Uppmätt [mA] / [kN]'), [{ text: 'Uppmätt ' }, { text: '[mA]', unit: true }, { text: ' / ' }, { text: '[kN]', unit: true }]);
  assert.deepEqual(unitParts(undefined), []);
  const css = readFileSync('src/documents/tableLooks.css', 'utf8') + readFileSync('src/documents/documents.css', 'utf8');
  assert.match(css, /\.dc-unit \{ text-transform: none; \}/);
  const workspace = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8'), page = readFileSync('src/documents/PageView.jsx', 'utf8');
  assert.equal((workspace.match(/<HeadingText text=/g) || []).length, 3, 'merged heads, merged labels and plain table heads');
  assert.match(page, /className="dc-unit">\[\{columnUnit\(index\)\}\]/);   // the column's unit, in mm or inch when chosen (DOC-090)
});

test('DOC-056: a figure only in unsaved text says to save; a saved one gives the server reason', () => {
  assert.equal(figureWhy('The document has no figure F-1.', true), 'Save to show the picture.');
  assert.equal(figureWhy('The document has no figure F-1.', false), 'The document has no figure F-1.');
  assert.equal(figureWhy('Figure F-1 names a file outside its project.', true), 'Figure F-1 names a file outside its project.');
  const page = readFileSync('src/documents/PageView.jsx', 'utf8');
  assert.match(page, /\[path, unit\.anchor, unit\.from, saved\?\.hash, saved\?\.unsaved\]/, 'the figure is asked again after each save');
});

test('DOC-060: a remembered document that is gone is forgotten', () => {
  assert.equal(isGone('There is no document User Library/P/Documents/Old.mt.'), true);
  assert.equal(isGone('Choose a document (.mt) of the library.'), false);
  assert.equal(isGone(undefined), false);
  assert.match(goneNotice('User Library/P/Documents/Old.mt'), /Old\.mt is no longer in the library/);
  const kept = new Map([[PATH_KEY, 'User Library/P/Documents/Old.mt']]);
  forgetPath({ removeItem: key => kept.delete(key) });
  assert.equal(kept.has('mt-docs.path'), false);
  forgetPath({ removeItem: () => { throw new Error('storage off'); } });   // a browser without storage is no error
});

test('DOC-074: lines, page units and register rows answer Enter and Space on themselves only', () => {
  let chosen = 0;
  const props = pressable(() => { chosen += 1; });
  assert.equal(props.tabIndex, 0);
  assert.equal(props.role, 'button');
  assert.equal(pressable(() => {}, 'row').role, 'row');
  const press = (key, inside = false) => { const element = {}; let stopped = false; props.onKeyDown({ key, currentTarget: element, target: inside ? {} : element, preventDefault: () => { stopped = true; } }); return stopped; };
  assert.equal(press('Enter'), true);
  assert.equal(press(' '), true);
  assert.equal(press('a'), false);
  assert.equal(press('Enter', true), false, 'a key on a link button inside is left to it');
  assert.equal(chosen, 2);
  const workspace = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8'), page = readFileSync('src/documents/PageView.jsx', 'utf8');
  assert.match(workspace, /onClick=\{pick\} \{\.\.\.pressable\(pick\)\}/);
  assert.match(workspace, /\{\.\.\.pressable\(\(\) => open\(row\.path, 'read'\), 'row'\)\}/);
  assert.match(page, /\.\.\.pressable\(open, holds \? 'group' : 'button'\)/);
});
