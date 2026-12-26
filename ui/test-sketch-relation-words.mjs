// Audit SK-014 (2026-12-08): the sketch UI says "relation" for what it used to call rule, constraint or mark. Code names and MT words stay.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readFileSync } from 'node:fs';
import { markMenuItems } from './src/sketch/sketchDimKinds.js';
import { readSketch } from './src/sketch/sketchModel.js';
import { readSource } from './testSource.mjs';

const read = path => readSource(new URL(path, import.meta.url), 'utf8');

test('the old words are gone from the sketch UI strings', () => {
  const old = {
    './src/sketch/SketchProperties.jsx': ['<h4>Rules</h4>', 'No rules on it.', 'Remove this rule', '<span>Rules</span>', 'rule marks (H, V'],
    './src/sketch/SketchPanels.jsx': ['Constraints and dimensions', 'No rules or dimensions yet.', "'Repeated rules'"],
    './src/sketch/SketchEditor.jsx': ['These constraints cannot', 'Rules on this shape', 'Select this rule', 'rule marks on this small shape', "'Over-constrained'", 'AutoConstrain rules<', 'Select the H mark', "'Relation marks'"],
    './src/sketch/sketchDimKinds.js': ['Hide relation marks'],
    './src/sketch/sketchTools.js': ['Keep constraints (yes / no)'],
    './src/commandMap.js': ["label: 'Rule marks'", "label: 'Select rules'", "label: 'Polygon rule'", "label: 'Constrainer'", "{ label: 'Constrain', stacked"],
  };
  for (const [path, words] of Object.entries(old)) { const text = read(path); for (const word of words) assert.ok(!text.includes(word), `${path} still says ${word}`); }
});

test('the right-click menu and panels say relation', () => {
  const m = readSketch(['point a 0 0', 'point b 1 0', 'line l a b', 'horizontal l']);
  const index = m.items.findIndex(item => item.t === 'horizontal');
  assert.ok(markMenuItems(m, index).some(item => item.label === 'Hide relations'));
  assert.match(read('./src/sketch/SketchProperties.jsx'), /<h4>Relations<\/h4>/);
  assert.match(read('./src/sketch/SketchPanels.jsx'), /Relations and dimensions/);
  assert.match(read('./src/commandMap.js'), /label: 'Select relations'/);
});
