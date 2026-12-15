// Sketch blocks in the editor (audit SK-114, SK-115, SK-030, SK-139): make, insert, open, close, explode, bring a shape in, and what a copy is under
// the tools. The solver's side is tests/test_sketch_blocks.py; here its answer is written by hand.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { applySolved, edgesOf, mergePoints, pointAt, readSketch, removeSelected, setFixed, trimEdge, writeSketch } from './src/sketch/sketchModel.js';
import { transformSelected } from './src/sketch/sketchTools.js';
import { blockNameProblem, blocksOf, bringShape, changeCopy, closeBlock, dropBlock, explodeCopy, insertCopy, makeBlock, mechanismNote, openBlock, pictureOfCopy, readBlock, shapeToSave } from './src/sketch/sketchBlocks.js';
import { copiesAt, copyHeld, readCopy, writeCopy } from './src/sketch/blockText.js';
import { newLink, writeLinked } from './src/sketch/linkedEdges.js';
import { brokenLink, linkOf } from './src/sketch/sketchLinkTool.js';
import { readSizes, writeSizes } from './src/sketch/sketchSizes.js';

const LINK = ['block link = point b 40mm 0mm; line bar O b; circle pin O 3mm', 'insert k1 link 10mm 20mm'];
// What the solver says of a sketch with link copies at the places given
const answer = places => ({
  points: Object.fromEntries(Object.entries(places).flatMap(([name, [u, v, turn]]) => [[`${name}.O`, [u, v]], [`${name}.b`, [u + 0.04 * Math.cos(turn * Math.PI / 180), v + 0.04 * Math.sin(turn * Math.PI / 180)]]])),
  radii: Object.fromEntries(Object.keys(places).map(name => [`${name}.pin`, 0.003])),
  parts: Object.fromEntries(Object.keys(places).flatMap(name => [[`${name}.bar`, { kind: 'line', points: [`${name}.O`, `${name}.b`] }], [`${name}.pin`, { kind: 'circle', center: `${name}.O` }]])),
  blocks: Object.fromEntries(Object.entries(places).map(([name, [u, v, turn]]) => [name, { u, v, turn, scale: 1, block: 'link' }])),
  written: Object.fromEntries(Object.keys(places).map(name => [`insert ${name} link 10mm 20mm`, [`point ${name}.O 10mm 20mm`, `point ${name}.b 50mm 20mm`, `line ${name}.bar ${name}.O ${name}.b`, `circle ${name}.pin ${name}.O 3mm`]])),
});
const solved = (model, places) => { const a = answer(places); return applySolved(model, a.points, a.radii, {}, a); };

test('a copy reads and writes its place, turn, scale and fixed', () => {
  for (const text of ['insert k1 link 10mm 20mm', 'insert k1 link 10mm 20mm turn 30 scale 2 fixed', 'insert k1 link -1mm 0mm fixed']) assert.equal(writeCopy(readCopy(text)), text);
  assert.equal(copiesAt(readSketch(LINK).items, { k1: { u: 0.01, v: 0.02, turn: 0 } }), null);      // not moved: the text stays as typed
});

test('a drag writes where the copy is now, and its shapes can be picked', () => {
  const model = solved(readSketch(LINK), { k1: [0.011, 0.02, 90] });
  assert.equal(writeSketch(model)[1], 'insert k1 link 11mm 20mm turn 90');
  assert.deepEqual(edgesOf(model).map(edge => edge.name), ['k1.bar', 'k1.pin']);
  assert.ok(Math.abs(pointAt(model, 'k1.b').v - 0.06) < 1e-12);
  assert.equal(writeSketch(explodeCopy(model, 'k1')).length, 5);      // found under its new text too
});

test('the selection becomes a block: what is between its shapes goes in, what reaches out names the copy', () => {
  const model = readSketch(['point a 10mm 10mm', 'point b 50mm 10mm', 'point c 90mm 40mm', 'line l1 a b', 'line l2 b c', 'horizontal l1', 'dim distance a b #0', 'dim dx O a #1', 'dim dy b c #2'], ['width := 40 mm', 'gap1 := 10 mm', 'rise := 30 mm']);
  const made = makeBlock(model, ['l1'], 'bar', 'a');
  assert.deepEqual(writeSketch(made.model), ['block bar = point b 40mm 0mm; line l1 O b; horizontal l1; dim distance O b #0', 'insert bar1 bar 10mm 10mm', 'point c 90mm 40mm', 'line l2 bar1.b c', 'dim dx O bar1.O #1', 'dim dy bar1.b c #2']);
  assert.equal(made.fixed, false);
  assert.match(makeBlock(model, ['l1'], 'c', 'a').error, /name of something/);
  assert.match(makeBlock(model, [], 'bar').error, /Select the lines/);
  assert.match(makeBlock(model, ['l1'], 'bar', 'c').error, /not a point of the selection/);
});

test('a block on the origin is held where it was, and a fixed point holds it too', () => {
  const origin = makeBlock(readSketch(['point b 40mm 0mm', 'line l1 O b', 'symmetric b c V', 'point c -40mm 0mm']), ['l1'], 'bar');
  assert.equal(writeSketch(origin.model)[1], 'insert bar1 bar 0mm 0mm fixed');
  assert.ok(writeSketch(origin.model).includes('symmetric bar1.b c V'));
  const held = makeBlock(readSketch(['point a 10mm 0mm fixed', 'point b 40mm 0mm', 'line l1 a b']), ['l1'], 'bar');
  assert.deepEqual(writeSketch(held.model), ['block bar = point b 30mm 0mm; line l1 O b', 'insert bar1 bar 10mm 0mm fixed']);
});

test('opening a block shows only what is in it; closing it changes every copy and keeps the sizes of both', () => {
  const model = readSketch(['block link = point b 40mm 0mm; line bar O b; dim distance O b #1', 'point p 0mm 5mm', 'insert k1 link 10mm 20mm', 'insert k2 link 0mm 0mm turn 90', 'dim dy O p #0'], ['rise := 5 mm', 'long := 40 mm']);
  const open = openBlock(model, 'link');
  assert.deepEqual(writeSketch(open), ['point b 40mm 0mm', 'line bar O b', 'dim distance O b #1']);
  const shorter = removeSelected(open, new Set(['r:2']));      // its size deleted: the outer sketch's stays, under its new number
  assert.deepEqual(shorter.dims, ['rise := 5 mm']);
  const closed = closeBlock({ ...shorter, items: [...shorter.items, ...readSketch(['circle hole b 2mm']).items] });
  assert.equal(closed.copies, 2);
  assert.deepEqual(writeSketch(closed.model), ['block link = point b 40mm 0mm; line bar O b; circle hole b 2mm', 'point p 0mm 5mm', 'insert k1 link 10mm 20mm', 'insert k2 link 0mm 0mm turn 90', 'dim dy O p #0']);
  assert.match(closeBlock({ ...open, items: [] }).error, /nothing in it/);
  assert.match(closeBlock({ ...open, items: readSketch(['face r 0']).items }).error, /reads another part/);
  assert.equal(closed.model.editing, undefined);
});

test('a click puts a copy in, joined to the point clicked', () => {
  const { model, name } = insertCopy(readSketch([...LINK, 'point p 5mm 5mm']), 'link', [0.005, 0.005], { turn: 45, on: 'p' });
  assert.equal(name, 'link1');
  assert.deepEqual(writeSketch(model).slice(-2), ['insert link1 link 5mm 5mm turn 45', 'coincident link1.O p']);
  assert.equal(writeSketch(changeCopy(model, 'link1', { turn: 0, fixed: true })).at(-2), 'insert link1 link 5mm 5mm fixed');
});

test('two copies dropped on each other are joined; a drawn point takes the copy\'s place', () => {
  const model = solved(readSketch([LINK[0], 'insert k1 link 10mm 20mm', 'insert k2 link 0mm 0mm', 'point p 0mm 0mm', 'point q 5mm 0mm', 'line l p q']), { k1: [0.01, 0.02, 0], k2: [0, 0, 0] });
  assert.equal(writeSketch(mergePoints(model, 'k1.b', 'k2.O')).at(-1), 'coincident k2.O k1.b');
  assert.equal(writeSketch(mergePoints(model, 'O', 'k2.O')).at(-1), 'coincident k2.O O');
  assert.equal(writeSketch(mergePoints(model, 'k1.b', 'p')).at(-1), 'line l k1.b q');
});

test('one line of a copy is never cut or deleted alone', () => {
  const model = solved(readSketch(LINK), { k1: [0.01, 0.02, 0] });
  assert.equal(trimEdge(model, 'k1.bar', 0.02, 0.02), model);
  assert.deepEqual(writeSketch(removeSelected(model, new Set(['e:k1.bar']))), [LINK[0]]);      // Delete takes the copy, the block stays
  const loose = readSketch([...LINK, 'point b 0mm 0mm', 'point c 1mm 0mm', 'line bar b c']);
  assert.deepEqual(writeSketch(removeSelected(loose, new Set(['e:bar']))), LINK);      // names inside a block are its own
});

test('Move, Rotate and Scale take a copy whole', () => {
  const model = solved(readSketch(LINK), { k1: [0.01, 0.02, 0] });
  const turned = transformSelected(model, new Set(['e:k1.bar']), (u, v) => [-v, u], 1, { turned: true });
  assert.equal(writeSketch(turned)[1], 'insert k1 link -20mm 10mm turn 90');
  assert.equal(writeSketch(transformSelected(model, new Set(['e:k1.bar']), (u, v) => [2 * u, 2 * v], 2))[1], 'insert k1 link 20mm 40mm scale 2');
});

test('a ready shape comes in with its sizes under free names', () => {
  const shape = { name: 'bar', group: 'Ready shapes', statements: ['block bar = point b 40mm 0mm; line l O b; dim distance O b width'], sizes: [{ name: 'width', value: '40 mm' }] };
  const { model, name } = bringShape(readSketch(['point bar 0mm 0mm'], ['width := 5 mm']), shape, { width: '25 mm' });
  assert.equal(name, 'bar_2');
  assert.deepEqual(model.dims, ['width := 5 mm', 'bar_2_width := 25 mm']);
  assert.deepEqual(writeSizes({ entities: writeSketch(model), dims: model.dims }).entities.at(-1), 'block bar_2 = point b 40mm 0mm; line l O b; dim distance O b bar_2_width');
  assert.ok(blockNameProblem(model, 'bar_2') && !blockNameProblem(model, 'bar_3'));
});

test('sizes by name are read and written inside a block', () => {
  const read = readSizes({ entities: ['block bar = point b 40mm 0mm; dim distance O b width; line l O b', 'insert k bar 0mm 0mm'], sizes: ['width = 40 mm'] });
  assert.equal(read.entities[0], 'block bar = point b 40mm 0mm; dim distance O b #0; line l O b');
  assert.equal(writeSizes({ entities: read.entities, dims: read.dimensions }).entities[0], 'block bar = point b 40mm 0mm; dim distance O b width; line l O b');
});

test('a block saved as a shape holds its sizes as numbers and the blocks it needs', () => {
  const model = readSketch(['block pin = circle c O 2mm; dim radius c #0', 'block arm = insert p pin 0mm 0mm fixed; point b 9mm 0mm; line l O b'], ['r := inputs.w / 2']);
  const saved = shapeToSave(model, 'arm', { length: () => 0.0125, angle: () => 0, count: () => 0 });
  assert.deepEqual(saved, { name: 'arm', statements: ['block pin = circle c O 2mm; dim radius c r', 'block arm = insert p pin 0mm 0mm fixed; point b 9mm 0mm; line l O b'], sizes: [{ name: 'r', value: '12.5 mm' }] });
});

test('a block in use is not deleted, and the note says how much can still move', () => {
  assert.match(dropBlock(readSketch(LINK), 'link').error, /^1 copy of link is in use/);
  assert.deepEqual(blocksOf(dropBlock(readSketch([LINK[0]]), 'link').model), []);
  assert.equal(mechanismNote(readSketch(LINK), { solved: true, dof: 1 }), '1 copy, 1 way left to move: drag one to turn the mechanism');
  assert.equal(readBlock({ t: 'raw', text: LINK[0] }).rows.length, 3);
  const picture = pictureOfCopy(solved(readSketch(LINK), { k1: [0.01, 0.02, 0] })).link;
  assert.deepEqual(picture.box.map(number => Math.round(number)), [7, -23, 43, 6]);
});

test('a derived sketch is one statement in the file, keeps where it was put, and unlinks into a block', () => {
  const link = newLink(readSketch([]), { sketches: ['outline.plane'] }, 'outline.plane', 'derived').statement;
  assert.equal(link, 'derived ref1 0 0mm 0mm fixed');
  const items = readSketch(['block ref1.sketch = point a -0.05 0.03 fixed ; line l a O ; circle c O 0.01 ; dim radius c 0.01', 'insert ref1 ref1.sketch 12mm 3mm turn 30']).items.map(item => ({ ...item, linkedStatement: link }));
  const model = { ...readSketch([]), items };
  assert.deepEqual(writeLinked(items), ['derived ref1 0 12mm 3mm turn 30']);
  assert.equal(linkOf(model, 'ref1.l'), link);
  const free = brokenLink(model, 'ref1.l').model;
  assert.ok(free.items.every(item => !item.linkedStatement));
  assert.match(writeSketch(free)[0], /^block ref1_block\d* = point a -50mm 30mm fixed; line l a O; circle c O 10mm; dim radius c 10mm$/);
  assert.match(writeSketch(free)[1], /^insert ref1 ref1_block\d* 12mm 3mm turn 30$/);
});

test('Fix on a point of a copy holds the whole copy', () => {
  const held = setFixed(readSketch(LINK), 'k1.b', true);
  assert.equal(writeSketch(held)[1], 'insert k1 link 10mm 20mm fixed');
  assert.equal(copyHeld(held, 'k1.bar'), true);
  assert.equal(writeSketch(setFixed(held, 'k1.b', false))[1], LINK[1]);
});
