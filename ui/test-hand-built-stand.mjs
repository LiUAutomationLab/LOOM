// A shaft stand built by hand in the app (2026-12-13): three parts made in different ways, inserted in an assembly and mated. The faults it showed, one test each.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { evaluateHint } from './src/expressionHints.js';
import { withoutUnusedFill } from './src/extrudeGroups.js';
import { zeroWords } from './src/plainWords.js';
import { lengthMetres } from './src/moduleCommands.js';
import { collectProblems } from './src/mtProblems.js';
import { indexSource } from './src/mtSymbols.js';
import { assemblyTree } from './src/assemblyTree.js';

const source = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8');

test('a size typed with a name says what it is and that it is kept', () => {
  assert.deepEqual(evaluateHint('thickness = 15 mm', 'Length', [], 'mm'), { value: 'kept as a new size, thickness' });
  assert.match(evaluateHint('thickness = 10 mm + 5 mm', 'Length', [], 'mm').value, /^= 15 mm, kept as a new size, thickness$/);
  assert.match(evaluateHint('thickness = 12 mm', 'Length', [{ name: 'thickness', type: 'Length', default: '15 mm' }], 'mm').value, /sets the size thickness/);
  assert.equal(lengthMetres('thickness = 15 mm'), lengthMetres('15 mm'));
});

test('a zero that is a choice is said as the choice', () => {
  assert.equal(zeroWords('Geometry.Hardware.HoleWizard', { name: 'depth', default: '0 m' }), 'through');
  assert.equal(zeroWords('Geometry.Solids.Cylinder', { name: 'height', default: '0 m' }, {}), 'default 100 mm');
  assert.equal(zeroWords('Geometry.Solids.Cylinder', { name: 'height', default: '0 m' }, { axisAt: '[Pick(1 mm, 2 mm, 3 mm)]' }), 'as clicked');
  assert.equal(zeroWords('Geometry.Solids.Cylinder', { name: 'height', default: '5 mm' }), null);
});

test('a size the panel filled in for a row it hides is not written', () => {
  const name = 'Geometry.Solids.Extrude', filled = { distance2: '10 mm' };
  const written = withoutUnusedFill(name, { distance: '20 mm', distance2: '10 mm' }, filled, () => '');
  assert.equal(written.distance, '20 mm'); assert.ok(!('distance2' in written));
  assert.equal(withoutUnusedFill(name, { distance2: '7 mm' }, filled, () => '').distance2, '7 mm', 'a size typed by hand is kept');
});

const BENCH = `MT Bench {
  steps {
    module My.Post post;
    module My.Pin pin;
      pin.placeDx = 80 mm;
    module Geometry.Assembly.MateSolid mate_1;
      mate_1.solid = pin.body;
      mate_1.parent = post.body;
  }
}`;
const module = (name, cls, line, bindings = {}) => ({ name, class: cls, line, bindings });

test('a mated part no longer says where it was set aside', () => {
  const rows = [module('post', 'My.Post', 3), module('pin', 'My.Pin', 4, { placeDx: '80 mm' })];
  const mate = module('mate_1', 'Geometry.Assembly.MateSolid', 6, { solid: 'pin.body', parent: 'post.body' });
  const note = list => assemblyTree(list, BENCH).components.find(row => row.module.name === 'pin').note;
  assert.match(note(rows), /at 80, 0, 0 mm/);
  assert.doesNotMatch(note([...rows, mate]), /at 80/);
});

test('the mate panel: the arrow turns the part over at its head only, Edges names an edge, OK stays on screen', () => {
  const view = source('ThreeWireframe.jsx');
  assert.match(view, /flipState\?\.mate && t < 0\.6\) return false/);
  assert.match(view, /pickAny \|\| entityMode !== 'edge'/);
  assert.match(source('DockedPanel.jsx'), /--slot-room/);
  assert.match(source('styles.css'), /var\(--slot-room, 100%\)/);
  assert.match(source('ModuleForm.jsx'), /onMouseDownCapture=\{holdRepeatedClick\}/);
});

test('one broken mate is one row, not one from the build and one from the assembly check', () => {
  const at = 'no longer holds after the build: the part is 29.8 mm away from where this mate put it on its parent';
  const modules = [module('mate_1', 'Geometry.Assembly.MateSolid', 6)], index = indexSource(BENCH);
  const evaluation = { ok: true, warnings: [`mate_1: ${at}`], trace: [{ instance_path: 'mate_1', outputs: {} }] };
  const rows = collectProblems({ text: BENCH, index, evaluation, modules, assemblyFindings: [{ item: 'mate_1', kind: 'broken', detail: `mate_1 ${at}` }, { item: 'pin', kind: 'free', detail: 'pin is not mated' }] });
  assert.equal(rows.filter(row => /no longer holds/.test(row.message)).length, 1);
  assert.equal(rows.filter(row => /not mated/.test(row.message)).length, 1);
});

test('Dimension: a circle and a straight line in either order measure centre to line (a diameter or the line length came)', () => {
  const click = source('sketch/sketchClick.js');
  assert.match(click, /ring && side && measureToLine\(current, ring\.c, side\)/);
  assert.match(click, /!measureToLine\(current, draft\.a, edge\)/, 'a point then a line goes the same way');
});

test('Project: stacked rims of several round bodies come in as circles, each once', async () => {
  const { addConverted, cleanProjection, edgesOf, emptySketch } = await import('./src/sketch/sketchModel.js');
  const ring = (r, n, phase = 0) => Array.from({ length: n }, (_, i) => [i, i + 1].map(k => { const t = phase + (2 * Math.PI * k) / n; return [r * Math.cos(t), r * Math.sin(t)]; }));
  const flipped = ring(0.01, 48).map(([a, b]) => [b, a]);
  const bush = [...ring(0.01, 48), ...flipped, ...ring(0.02, 60), ...ring(0.02, 60), [[0.01, 0], [0.01, 0]]];      // both rims of each, and an edge seen end on
  const shaft = [...ring(0.01, 40, 0.1), ...ring(0.01, 40, 0.1)];      // fits the bore, meshed differently
  const edges = edgesOf(addConverted(emptySketch(), [bush, shaft].map(cleanProjection), true, true));
  assert.deepEqual(edges.map(edge => edge.t), ['circle', 'circle']);
  assert.ok(edgesOf(addConverted(emptySketch(), bush)).length > 100, 'uncleaned, the same rings are loose pieces');
});

test('the first dimension does not scale edges taken from the model, and a projected circle keeps its size', async () => {
  const { addConverted, addDimension, addEdge, addPoint, curveFixed, edgesOf, emptySketch } = await import('./src/sketch/sketchModel.js');
  const { scaleToFirstDimension } = await import('./src/sketch/sketchTools.js');
  const square = [[0, 0], [0.12, 0], [0.12, 0.07], [0, 0.07]], sides = square.map((p, i) => [p, square[(i + 1) % 4]]);
  const ring = Array.from({ length: 40 }, (_, i) => [i, i + 1].map(k => [0.05 + 0.009 * Math.cos(Math.PI * k / 20), 0.03 + 0.009 * Math.sin(Math.PI * k / 20)]));
  let m = addConverted(emptySketch(), [...sides, ...ring]), centre;
  const circle = edgesOf(m).find(edge => edge.t === 'circle');
  assert.equal(curveFixed(m, circle.name), true); assert.equal(circle.r, 0.009);
  [m, centre] = addPoint(m, 0.02, 0.03); [m] = addEdge(m, 'circle', { c: centre, r: 0.004 });
  const corner = m.items.find(item => item.t === 'point').name, after = addDimension(m, { kind: 'dx', a: corner, b: centre }, '30 mm');
  assert.equal(scaleToFirstDimension(m, after, 0.03), after);
});

test('the solid of a placed part is named as its own file names it, not guessed as .solid', async () => {
  const { solidNameOf } = await import('./src/solidName.js');
  const text = 'output Solid base source steps.stand_base_1.extrude_1;\noutput Solid bush source steps.mate_solid_1.solid;\nmate_solid_1.solid = flanged_bush_1.cylinder_1; // x.solid = bolt_1.wrong;';
  assert.equal(solidNameOf(text, 'stand_base_1'), 'stand_base_1.extrude_1');
  assert.equal(solidNameOf(text, 'flanged_bush_1'), 'flanged_bush_1.cylinder_1');
  assert.equal(solidNameOf(text, 'mate_solid_1'), 'mate_solid_1.solid');
  assert.equal(solidNameOf(text, 'bolt_1'), 'bolt_1.solid'); assert.equal(solidNameOf(text, ''), '');
  for (const file of ['sketch/SketchEditor.jsx', 'ChatPanel.jsx', 'KnowledgeRows.jsx', 'p6/P6Dialogs.jsx']) assert.match(source(file), /solidNameOf\(/, file);
});

test('a sketch is not started on a curved face without a word', () => {
  assert.match(source('ThreeWireframe.jsx'), /planar: facePlanar\(hit\.object\.geometry/);
  assert.match(source('LibraryWorkspace.jsx'), /event\.detail\.planar === false[\s\S]{0,900}sketch\.tangent-plane/);
});

test('Ctrl+A with the value box open selects the value, not the whole sketch', () => {
  assert.match(source('sketch/sketchKeyHandler.js'), /=== 'a'\) \{[^\n]*\n\s*event\.preventDefault\(\);[^\n]*promptBox\.current\.select\(\); return;/);
});
