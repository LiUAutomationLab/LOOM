// Faults found by using the sketch by hand in the running app (2026-12-14): one test for each.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { indexSource, unknownNames } from './src/mtSymbols.js';
import { heldToPart, snapSpot } from './src/sketch/sketchLinkTool.js';
import { askMove } from './src/sketch/sketchMoveHandles.js';
import { offsetRef, readSketch, stringsIn } from './src/sketch/sketchModel.js';
import { nameSizes, numberedBindings } from './src/sketch/sketchSizes.js';
import { scaleToFirstDimension } from './src/sketch/sketchTools.js';
import { sizeName } from './src/sketch/sizeName.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

test('the first diameter of a sketch is diameter1, not diameter2', () => {
  const model = nameSizes({ ...readSketch(['point c 0 0', 'circle k c 5mm', 'circle m c 9mm', 'dim diameter k #0', 'dim diameter m #1'], ['10 mm', '18 mm']), angles: [] });
  assert.deepEqual(model.dims.map(sizeName), ['diameter1', 'diameter2']);
});
test('the names in a list of sizes are not called undeclared; a wrong one still is', () => {
  const text = 'MT P {\n  steps {\n    module Geometry.Sketches.Sketch s;\n      s.sizes = [\n      width = 80 mm,\n      half = width / 2,\n      odd = widht / 2\n    ];\n      s.q = width;\n  }\n}\n';
  assert.deepEqual(unknownNames(indexSource(text)).map(row => row.message.split(' ')[0]), ['widht', 'width']);
});
test('the first size scales a new free drawing only: not a DXF, not a sketch opened again, not shapes with lengths of their own', () => {
  const rows = ['point c 10mm 0mm', 'circle k c 5mm', 'point a 30mm 0mm', 'circle m a 5mm'], before = readSketch(rows), after = model => ({ ...model, dims: ['8 mm'], items: [...model.items, { t: 'dim', kind: 'diameter', edge: 'k', value: '#0' }] });
  assert.notEqual(scaleToFirstDimension(before, after(before), 0.008).items[0].u, undefined);
  assert.equal(scaleToFirstDimension(before, after(before), 0.008).items.find(item => item.name === 'k').r, 0.004);
  const real = { ...before, trueSize: true };
  assert.equal(scaleToFirstDimension(real, after(real), 0.008).items.find(item => item.name === 'm').r, 0.005);
  const text = readSketch([...rows, 'text t a 5mm "A"']);
  assert.equal(scaleToFirstDimension(text, after(text), 0.008).items.find(item => item.name === 'm').r, 0.005);
  const editor = source('sketch/SketchEditor.jsx');
  assert.match(editor, /addStatements\(live\.current\.model, rows\), trueSize: true/); assert.match(editor, /session\.name \? \{ trueSize: true \}/);
});
test('a point drawn on the middle of an edge of the part is held to the middle', () => {
  assert.deepEqual(snapSpot({ onBody: { at: [0.1, 0.035], kind: 'midpoint' } }), { at: [0.1, 0.035], kind: 'midpoint' });
  const rows = ['point ref1.p2 100mm 0mm fixed', 'point ref1.p3 100mm 70mm fixed', 'line ref1.e2 ref1.p2 ref1.p3', 'point m 100mm 35mm', 'point q 100mm 20mm'], model = readSketch(rows);
  assert.deepEqual(heldToPart(model, 'm', 'ref1.e2').items.at(-1), { t: 'midpoint', a: 'm', b: 'ref1.e2' });
  assert.deepEqual(heldToPart(model, 'q', 'ref1.e2').items.at(-1), { t: 'online', a: 'q', b: 'ref1.e2' });
});
test('the sizes in the panel can be typed, also in a sketch with numbered sizes', () => {
  const panel = source('sketch/SketchProperties.jsx');
  assert.match(panel, /sizeRows\(model\)\.length > 0/); assert.match(panel, /label=\{`Value of /);
});
test('the open sketch hides the sizes the model view draws; a linked edge brings no size of its own', () => {
  assert.match(source('styles.css'), /body:has\(\.sketch-editor\) \.view-dimensions \{ display: none; \}/);
  assert.match(source('sketch/SketchEditor.jsx'), /!item\.hidden && !item\.linkedStatement/);
});
test('a click on a menu row that the pointer opened keeps it open', () => {
  assert.match(source('SceneMenu.jsx'), /setOpen\(event\.detail \|\| open !== item\.id \? item\.id : null\)/);
});
test('shapes drawn quickly on the part are linked one after the other, also when the tool changes meanwhile', () => {
  const editor = source('sketch/SketchEditor.jsx');
  assert.match(editor, /if \(!linkingSnap\.current\) snapSpots\.current = \[\]/); assert.match(editor, /\[model, snapTurn\]/); assert.match(editor, /if \(live\.current\.model !== now\) \{ later\(\); return; \}/);
});
test('a relation shown at both its shapes has two marks with keys of their own: one stayed on the paper after both shapes were deleted', () => {
  assert.match(source('sketch/SketchEditor.jsx'), /ruleGlyphs\.map\(\(glyph, order\) => <g key=\{`\$\{glyph\.key\}:\$\{order\}`\}/);
});
test('a letter under the pointer picks its text, with a click, a double-click and a right-click', () => {
  assert.match(source('sketch/SketchEditor.jsx'), /const wordsAt = at =>/); assert.match(source('sketch/SketchEditor.jsx'), /runOnContext\(\{ wordsAt/); assert.match(source('sketch/sketchPointer.js'), /ctx\.wordsAt/);
});
test('the width of a slot along a spline stands on the drawing, where a double-click changes it', () => {
  const model = readSketch(['point a 0 0', 'point b 1 1', 'point c 2 0', 'spline s a b c', 'construction s', 'offset S1 #0*0.5 s symmetric caparc'], ['6 mm']);
  assert.deepEqual(offsetRef(model.items.at(-1)), { index: 0, minus: false, scale: '*0.5', name: 'S1', edges: ['s'] });
  const editor = source('sketch/SketchEditor.jsx');
  assert.match(editor, /edge\.t === 'spline'\) \{ const line = edgeLine\(edge\)/); assert.match(editor, /'\*0\.5' \? 'Width'/);
});
test('a click on the ring of the move handles asks for the turn first: what was typed moved the shape across', () => {
  assert.deepEqual(['u', 'v', 'turn', 'uv'].map(handle => askMove(new Set(), [0, 0], [], handle).ask[0].key), ['du', 'dv', 'turn', 'du']);
});
test('Inspect and Relations of a sketch bring the side tab they open in forward, also from the Chat', () => {
  assert.match(source('sketch/SketchEditor.jsx'), /if \(panel && slot\) window\.dispatchEvent\(new Event\('mt-open-inspector'\)\)/);
  assert.match(source('LibraryWorkspace.jsx'), /addEventListener\('mt-open-inspector', inspectorOn\)/);
});
test('a saved sketch with a text opens again with its words: the quotes round them are escaped in the file', () => {
  assert.deepEqual(stringsIn(String.raw`["text T1 p 6mm \"W{width} \u00c5\"", "circle k p 5mm"]`), ['text T1 p 6mm "W{width} Å"', 'circle k p 5mm']);
});
test('the faint drawing of a sketch in the 3D view gets the words of a text too', () => {
  const made = numberedBindings({ entities: String.raw`["point p 0 0", "text T1 p high \"W{wide}\""]`, sizes: '[high = 6 mm, wide = 40 mm]' }, []);
  assert.deepEqual(stringsIn(made.entities), ['point p 0 0', 'text T1 p #0 "W40 mm"']);
});
