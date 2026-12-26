import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addUnit, lineOfAnchor, nextAnchor } from './src/documents/addUnit.js';
import { setAbout } from './src/documents/newDocument.js';

// The low bugs of the Documents audit of 2026-12-18 (docs/audits/DOCUMENTS_AUDIT_2026-12-18.md, round 4): DOC-042, 046, 049, 053, 054, 055, 058, 059, 061, 064, 071.

test('DOC-053: an anchor named in prose or a comment is not counted', () => {
  const text = 'MT X {\n  document {\n    paragraph "See R-12 of ISO 9001.";\n    requirement R-2 shall "x" { } // was R-30\n  }\n}\n';
  assert.equal(nextAnchor(text, 'R'), 'R-3');
});

test('DOC-054: an Add into an empty document { } is indented and keeps the brace on its own line', () => {
  const made = addUnit('MT X {\n  descriptor { role Document; }\n  document { }\n}\n', 'warning');
  assert.equal(made.text, 'MT X {\n  descriptor { role Document; }\n  document {\n    warning "…";\n  }\n}\n');
  assert.equal(made.text.slice(made.from, made.to), '…');
  assert.equal(addUnit('MT X {\n  document { // later\n  }\n}\n', 'warning').text, 'MT X {\n  document { // later\n    warning "…";\n  }\n}\n');   // a comment stays
});

test('DOC-055: a CRLF file keeps CRLF after an Add, and the placeholder is still chosen', () => {
  const made = addUnit('MT X {\r\n  document {\r\n    paragraph "a";\r\n  }\r\n}\r\n', 'warning');
  assert.equal(made.text, 'MT X {\r\n  document {\r\n    paragraph "a";\r\n    warning "…";\r\n  }\r\n}\r\n');
  assert.doesNotMatch(made.text, /[^\r]\n/);
  assert.equal(made.text.slice(made.from, made.to), '…');
});

test('DOC-058: the chosen unit is found where it is in the code now', () => {
  const text = 'MT X {\n  document {\n    paragraph "R-1 is below";\n    paragraph "new";\n    requirement R-1 shall "x" { }\n  }\n}\n';
  assert.equal(lineOfAnchor(text, 'R-1'), 5);
  assert.equal(lineOfAnchor(text, 'R-10'), 0);
  const workspace = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8');
  assert.match(workspace, /lineOfAnchor\(now\.draft\.text, now\.selected\.anchor\)/);
  assert.match(workspace, /The page is still catching up with the code/);
});

test('DOC-059: an about with braces of its own is replaced whole, never written twice', () => {
  const source = 'MT D {\n  descriptor { role Document; }\n  about { object Old; configuration { serial "0400"; } summary "Keep } me"; }\n  document { paragraph "x" about "P-1"; }\n}\n';
  const next = setAbout(source, 'New');
  assert.equal(next.match(/^\s*about \{/gm).length, 1);
  assert.match(next, /about \{ summary "Keep \} me"; object New; level type; \}/);
  assert.match(next, /paragraph "x" about "P-1";/);
});

test('DOC-042, 046: print leaves the controls out and waits for the pictures', () => {
  const print = readFileSync('src/documents/printPage.js', 'utf8');
  assert.match(print, /SCREEN_ONLY = '\.dc-lang, \.dc-swap, \.dc-file/);
  assert.match(print, /copy\.querySelectorAll\('img'\)/);
  assert.match(readFileSync('src/documents/documents.css', 'utf8'), /\.dc-lang, \.dc-swap, \.dc-file, \.dc-measure \{ display: none; \}/);
});

test('DOC-049, 061, 064, 071: translation of a bare column name, stale cards, ribbon checks, tab choice', () => {
  const lang = readFileSync('src/documents/Languages.jsx', 'utf8'), workspace = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8');
  assert.match(lang, /bareName\(key\) === text/);
  assert.match(workspace, /\[doc\?\.path, doc\?\.content_hash, project\]/);
  assert.match(workspace, /useEffect\(\(\) => \{ setReport\(null\); \}, \[doc\?\.content_hash\]\)/);
  assert.match(workspace, /Choose a project in the list first/);
  assert.match(workspace, /Publish makes the next revision of a specification/);
  assert.match(workspace, /!tabChosen\.current\) setFamily\(docFamily\)/);
});
