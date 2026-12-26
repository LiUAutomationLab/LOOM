// Audit SK-018 (2026-12-08): the context toolbar on a selection has 28 px buttons with tooltips, a Dimension button that starts the
// Dimension tool with the picks already made, and Construction for lines and curves (Equal and the rest come from applicableRelations).
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { applicableRelations, dimensionStart } from './src/sketch/sketchMenus.js';
import { edgesOf, readSketch } from './src/sketch/sketchModel.js';
import { readSource } from './testSource.mjs';

const model = readSketch(['point a 0 0', 'point b 0.04 0', 'point c 0.04 0.03', 'point d 0 0.03', 'point e 0.02 0.05', 'point f 0.07 0.04',
  'line l1 a b', 'line l2 b c', 'line l3 d c', 'line l4 a e', 'circle k f 0.005']);
const edge = name => edgesOf(model).find(row => row.name === name);

test('two picks: what the Dimension tool would hold after the same clicks', () => {
  assert.deepEqual(dimensionStart(model, ['a', 'b'], []), { placing: { a: 'a', b: 'b' } }, 'level points: one click places it');
  assert.deepEqual(dimensionStart(model, ['a', 'c'], []), { a: 'a', b: 'c', place: true }, 'slanted points: the click says across, up or straight');
  assert.deepEqual(dimensionStart(model, [], [edge('l1'), edge('l2')]), { placeAngle: { first: 'l1', second: 'l2' } }, 'two lines at an angle');
  assert.deepEqual(dimensionStart(model, [], [edge('l1'), edge('l3')]), { placeApart: { kind: 'between', a: 'l1', b: 'l3' } }, 'two parallel lines: the distance');
  assert.deepEqual(dimensionStart(model, ['d'], [edge('l1')]), { placing: { a: 'd', b: 'a', kind: 'dy', toLine: 'l1' } }, 'a point and a level line');
  assert.deepEqual(dimensionStart(model, ['b'], [edge('l4')]), { placeApart: { kind: 'gap', a: 'b', b: 'l4' } }, 'a point and a sloping line');
  assert.deepEqual(dimensionStart(model, ['a'], [edge('k')]), { placing: { a: 'a', b: 'f' } }, 'a point and a circle: to its centre');
});

test('one pick: a length or a radius; nothing for what has no one dimension', () => {
  assert.deepEqual(dimensionStart(model, [], [edge('l1')]), { placing: { a: 'a', b: 'b', line: 'l1' } });
  assert.deepEqual(dimensionStart(model, [], [edge('k')]), { placing: { edge: 'k' } });
  assert.equal(dimensionStart(model, ['a'], []), null);
  assert.equal(dimensionStart(model, ['a', 'b', 'c'], []), null);
  assert.equal(dimensionStart(model, ['a'], [edge('l1')]), null, 'a point that is an end of the line');
});

test('Equal is offered for two lines', () => {
  assert.ok(applicableRelations([], [edge('l1'), edge('l2')]).includes('equal'));
});

test('the editor shows Dimension and Construction in a 28 px bar', () => {
  const source = readSource(new URL('./src/sketch/SketchContextBar.jsx', import.meta.url), 'utf8');      // moved out of SketchEditor.jsx (audit SK-046)
  const css = readSource(new URL('./src/sketch/sketchContextBar.css', import.meta.url), 'utf8');
  assert.match(source, /dimensionStart\(model, pts, rows\)/);
  assert.match(source, /aria-label="Dimension" onClick=\{\(\) => \{ const start = contextBar\.dim; setTool\('dimension'\);/);
  assert.match(source, /p3Command\('construction-toggle'\)/);
  assert.match(css, /\.sk-context-bar button \{[^}]*width: 28px; height: 28px;/);
});
