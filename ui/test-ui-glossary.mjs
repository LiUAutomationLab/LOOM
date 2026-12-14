// Audit X-006 (2026-12-08): one word per idea on screen. The ribbon's labels, tips and "use" lines and the tool prompts are read
// and checked against src/uiGlossary.js (docs/UI_GLOSSARY.md says why each word was picked).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { glossaryProblem, AVOID } from './src/uiGlossary.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const quoted = text => [...text.matchAll(/'((?:[^'\\\n]|\\.)*)'|`((?:[^`\\]|\\.)*)`/g)].map(m => m[1] ?? m[2]);

test('X-006: the glossary catches the words it should and lets tool names through', () => {
  assert.deepEqual(glossaryProblem('Snap to the center of the arc'), { word: 'center', instead: 'centre' });
  assert.equal(glossaryProblem('Change the colors')?.instead, 'colour');
  assert.equal(glossaryProblem('Run the optimizer')?.instead, 'optimise / optimiser / optimisation');
  assert.equal(glossaryProblem('Add a sketch constraint')?.word, 'sketch constraint');
  assert.equal(glossaryProblem('AutoConstrain adds relations'), null);
  assert.equal(glossaryProblem('Constraints set the limits'), null);
  assert.equal(glossaryProblem('The centre and the colour'), null);
  assert.ok(AVOID.length >= 5);
});

test('X-006: ribbon labels, tips and use lines keep to the glossary', () => {
  const source = read('./src/commandMap.js');
  const strings = [...source.matchAll(/\b(?:label|tip|use|kind|title):\s*'((?:[^'\\\n]|\\.)*)'/g)].map(m => m[1]);
  assert.ok(strings.length > 500, `read ${strings.length} ribbon strings`);
  const bad = strings.map(text => [text, glossaryProblem(text)]).filter(([, problem]) => problem);
  assert.deepEqual(bad.map(([text, p]) => `${p.word} -> ${p.instead}: ${text.slice(0, 80)}`), []);
});

test('X-006: tool prompts and hints keep to the glossary', () => {
  const files = readdirSync(new URL('./src/', import.meta.url))
    .filter(name => /^(toolPrompts\w*|commandHints|hints)\.js$/.test(name));
  assert.ok(files.length >= 5, files.join(', '));
  const bad = [];
  for (const name of files) {
    for (const text of quoted(read(`./src/${name}`))) {
      const problem = glossaryProblem(text);
      if (problem) bad.push(`${name}: ${problem.word} -> ${problem.instead}: ${text.slice(0, 80)}`);
    }
  }
  assert.deepEqual(bad, []);
});

test('X-006: the glossary doc names every word the lint checks', () => {
  const doc = new URL('../docs/UI_GLOSSARY.md', import.meta.url);
  assert.ok(existsSync(doc));
  const text = readFileSync(doc, 'utf8');
  for (const word of ['relation', 'centre', 'colour', 'optimise', 'Reverse', 'Flip', 'Bend table', 'test-ui-glossary.mjs']) {
    assert.ok(text.includes(word), word);
  }
});
