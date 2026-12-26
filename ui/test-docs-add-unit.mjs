import test from 'node:test';
import assert from 'node:assert/strict';
import { addUnit, nextAnchor, statementAt } from './src/documents/addUnit.js';

// The Add buttons of Documents (proposal D): each writes ordinary MT text. Whether the server reads it was tried on the example documents (ExamplePumps);
// these check where it goes and what is chosen to be written over.
const SOURCE = `MT Spec {
  descriptor { role Document; id "S-1"; title "Spec"; profile norm; status draft; }
  document {
    section "1 Scope" {
      paragraph "It holds for {braces}; and semicolons in quotes.";
      requirement R-1 shall "Mass" : Plate.mass <= 2 kg;
    }
    procedure "2 Steps" {
      step 1 "Clean.";
      step 2 "Tighten.";
    }
    section "3 Results" {
      table T-1 "Sizes" {
        columns "Size", "Clearance [mm]";
        row "M5", 5.5;
      }
      message M-1 from "a@x.com" to "b@x.com" date "2026-01-01T10:00:00" subject "Torque" { paragraph "Hi."; }
    }
  }
}
`;
const line = text => SOURCE.split('\n').findIndex(row => row.includes(text)) + 1;
const chosen = made => made.text.slice(made.from, made.to);

test('statements are found by their line, past quotes that hold braces and semicolons', () => {
  assert.equal(statementAt(SOURCE, line('requirement R-1')).row.word, 'requirement');
  assert.equal(statementAt(SOURCE, line('requirement R-1')).chain[0].word, 'section');
  assert.equal(statementAt(SOURCE, line('step 2')).chain[0].word, 'procedure');
  assert.equal(nextAnchor(SOURCE, 'R'), 'R-2');
  assert.equal(nextAnchor(SOURCE, 'D'), 'D-1');
});

test('a requirement goes after the chosen line, with the next anchor, and its words are chosen to be written over', () => {
  const made = addUnit(SOURCE, 'requirement', line('paragraph "It holds'));
  assert.match(made.text, /in quotes\.";\n {6}requirement R-2 shall "…" \{ \}\n {6}requirement R-1/);
  assert.equal(chosen(made), '…');
});

test('with nothing chosen a line goes at the end of the document; a section goes after the section of the chosen line', () => {
  const end = addUnit(SOURCE, 'warning');
  assert.match(end.text, /\n {4}\}\n {4}warning "…";\n {2}\}\n\}/);
  const section = addUnit(SOURCE, 'section', line('step 1'));
  assert.match(section.text, /step 2 "Tighten.";\n {4}\}\n {4}section "4 …" \{\n {6}paragraph "…";\n {4}\}/);
});

test('a step is numbered in its procedure, and a leaf added to a chosen section goes last inside it', () => {
  assert.match(addUnit(SOURCE, 'step', line('procedure "2 Steps"')).text, /step 2 "Tighten.";\n {6}step 3 "…";\n {4}\}/);
  assert.match(addUnit(SOURCE, 'value', line('section "1 Scope"')).text, /Plate.mass <= 2 kg;\n {6}value V-1 measured "…" 0 mm;\n {4}\}/);
});

test('applies when is said of the chosen line, before its semicolon; an old one is chosen to be written over', () => {
  const made = addUnit(SOURCE, 'when', line('requirement R-1'));
  assert.match(made.text, /Plate.mass <= 2 kg applies when "…";/);
  const again = addUnit(made.text, 'when', line('requirement R-1'));
  assert.equal(again.text, made.text);
  assert.equal(chosen(again), '…');
  assert.match(addUnit(SOURCE, 'when', 0).refused, /Choose a line/);
  assert.match(addUnit(SOURCE, 'when', line('section "1 Scope"')).refused, /inside the section/);
});

test('a row and a column of the chosen table', () => {
  const row = addUnit(SOURCE, 'row', line('table T-1'));
  assert.match(row.text, /row "M5", 5.5;\n {8}row "…", "";\n/);
  const column = addUnit(SOURCE, 'column', line('table T-1'));
  assert.match(column.text, /columns "Size", "Clearance \[mm\]", "New column";/);
  assert.match(column.text, /row "M5", 5.5, "";/);
  assert.equal(chosen(column), 'New column');
  assert.match(addUnit(SOURCE, 'row', line('step 1')).refused, /Choose a table/);
});

test('an answer swaps sender and receiver; a proposal quotes the message it is in', () => {
  const answer = addUnit(SOURCE, 'answer');
  assert.match(answer.text, /message M-2 from "b@x.com" to "a@x.com" date "[\d-]+T[\d:]+" subject "Re: Torque" \{\n {6}paragraph "…";\n {4}\}/);
  assert.match(addUnit(SOURCE, 'proposal', line('message M-1')).text, /paragraph "Hi\.";\s*decision D-1 proposed "…" quotes M-1;/);
});

test('a decision of a change order says where it applies, who decided and when; a word the language lacks is refused', () => {
  assert.match(addUnit(SOURCE, 'decision').text, /decision D-1 accepted "…" applies when "serial … and later" authority "Change board" signed "\d{4}-\d\d-\d\d" effective "\d{4}-\d\d-\d\d";/);
  assert.match(addUnit(SOURCE, 'follows').refused, /no Add for follows/);
  assert.match(addUnit('MT X { descriptor { id "X"; } }', 'warning').refused, /no document block/);
});
