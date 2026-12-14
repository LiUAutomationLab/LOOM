// Audit SK-017 (2026-12-08): the sketch tool's options in a compact panel docked at the left (beside the Browser), short labels with the long text as tooltips,
// and a Construction switch for the tools that draw.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { CONSTRUCTION_TOOLS, SHORT_MAX, TOOL_TITLES, asConstruction, shortLabel, showsPanel } from './src/sketch/sketchToolPanel.js';
import { addEdge, addPoint, isConstruction } from './src/sketch/sketchModel.js';

const editor = readFileSync(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8');
const panel = readFileSync(new URL('./src/sketch/SketchToolPanel.jsx', import.meta.url), 'utf8');
const css = readFileSync(new URL('./src/sketch/sketch.css', import.meta.url), 'utf8');

// The editor's list of ways ([id, long label]) per tool (sketchToolPanel.js), read from its source so a new way is checked too.
const variantTable = (() => {
  const body = /export const VARIANTS = \{([\s\S]*?)\};\r?\n/.exec(readFileSync(new URL('./src/sketch/sketchToolPanel.js', import.meta.url), 'utf8'))[1], table = {};      // moved out of the editor (audit SK-046)
  for (const [, tool, list] of body.matchAll(/(\w+): \[((?:\['[^']*', '[^']*'\](?:, )?)+)\]/g)) table[tool] = [...list.matchAll(/\['([^']*)', '([^']*)'\]/g)].map(([, id, long]) => [id, long]);
  return table;
})();

test('every way of every tool has a short label that fits the narrow panel, and a title', () => {
  assert.equal(Object.keys(variantTable).length, Object.keys(TOOL_TITLES).length - 2, 'the list of ways was read');      // every tool with ways (axis and ellipse have none)
  for (const [tool, ways] of Object.entries(variantTable)) {
    assert.ok(TOOL_TITLES[tool], `${tool} has a title`);
    for (const [id, long] of ways) assert.ok(shortLabel(tool, id, long).length <= SHORT_MAX, `${tool}:${id} "${shortLabel(tool, id, long)}" is short`);
  }
  for (const [id, long] of [['inscribed', 'Inscribed'], ['circumscribed', 'Circumscribed'], ['edge', 'Edge']]) assert.ok(shortLabel('polygonMode', id, long).length <= SHORT_MAX);
  assert.equal(shortLabel('trim', 'closest', 'Trim to closest (drag an end to extend)'), 'Closest');
  assert.equal(shortLabel('new', 'x', 'Somethinglonger than that'), 'Something'.slice(0, SHORT_MAX - 1) + '…');      // an unknown way still fits
});

test('the panel shows for tools with ways and for tools that draw', () => {
  assert.ok(showsPanel('trim', variantTable) && showsPanel('ellipse', variantTable) && showsPanel('rect', variantTable));
  assert.ok(!showsPanel('select', variantTable) && !showsPanel('horizontal', variantTable));
  for (const tool of CONSTRUCTION_TOOLS) assert.ok(TOOL_TITLES[tool]);
});

test('Construction on: the shapes the tool draws are construction, what was there stays as it was', () => {
  let m = { items: [] }, a, b, c, old, line;
  [m, a] = addPoint(m, 0, 0); [m, b] = addPoint(m, 1, 0); [m, old] = addEdge(m, 'line', { a, b });
  const before = m;
  [m, c] = addPoint(m, 1, 1); [m, line] = addEdge(m, 'line', { a: b, b: c });
  const after = asConstruction(before, m);
  assert.ok(isConstruction(after, line) && !isConstruction(after, old));
  assert.equal(asConstruction(after, after), after);      // nothing new: nothing changes
});

test('the editor docks the panel at the left, beside the Browser, with long text as tooltips and keys kept on the sketch', () => {
  assert.match(editor, /showsPanel\(tool, VARIANTS\) && <SketchToolPanel /);
  assert.doesNotMatch(editor, /sk-chip sk-tool-options/);                                   // the chip at the top right is gone
  assert.match(editor, /if \(drawAsConstruction\.current\) next = asConstruction\(live\.current\.model, next\)/);
  assert.match(panel, /title=\{long\} aria-label=\{long\}/);                                // the long text: tooltip and the name read out
  assert.match(panel, /onMouseDown=\{keepFocus\}/);                                         // a click does not take Enter/Esc/letters from the sketch
  assert.match(css, /\.sk-tool-panel \{ position: absolute; top: 46px; left: 10px;/);
  assert.match(css, /\.three-viewport:has\(> \.browser-tree:not\(\.browser-right\):not\(\.browser-free\)\) \.sk-tool-panel \{ left: calc\(var\(--browser-width, 230px\) \+ 22px\); \}/);
  for (const label of ['polygon sides', 'polygon size', 'Keep trimmed entities as construction geometry', 'Ignore trimming of construction geometry']) assert.ok(panel.includes(label), label);   // the names other tests and screen readers use
});
