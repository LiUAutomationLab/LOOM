import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';

// Pass 10: the equation curve box asks in the document's units. (A source check: the box lives in the editor component.)
const source = readFileSync(new URL('./src/sketch/sketchP3Commands.js', import.meta.url), 'utf8');      // moved out of the editor (audit SK-046)
test('the equation curve scales what is typed into metres by the file\'s unit', () => {
  assert.match(source, /Equation curve \(\$\{unit\}, t from start to end\)/);
  assert.match(source, /`\(\$\{String\(text\)\.replace\(\/"\/g, ''\)\}\)\*\$\{scale\}`/);
});
