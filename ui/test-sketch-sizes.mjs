// Names for sketch sizes (choice 2A, 2026-12-13): numbered entries with the name in front inside the editor, names in the file.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { addDimension, evalAngle, evalCount, evalDimension, pruneDimensions, readSketch, removeRule, setDimension, writeSketch } from './src/sketch/sketchModel.js';
import { nameSizes, numberedBindings, readSizes, renameSize, sizeNameProblem, sizesToKeep, withSizeNames, writeSizes } from './src/sketch/sketchSizes.js';
import { fromField, nameProblem, shownValue, sketchParameters } from './src/sketch/sketchDimBox.js';
import { pillEditBindings, sketchPillRows } from './src/instant3d.js';
import { sketchDrawing } from './src/sketchProfiles.js';
import { readSource } from './testSource.mjs';

const PARAMETERS = [{ name: 'd', type: 'Length', default: '5 mm' }, { name: 'k', type: 'Integer', default: '4' }];
const SKETCH = { entities: ['rectangle r centre O width height', 'fillet f1 r.p1 corner', 'point c 5mm 0mm', 'circle h c 2mm', 'dim diameter h bore', 'offset o -corner r.s1', 'pattern p circular O n tilt h'],
  dimensions: [], angles: [], counts: [], sizes: ['width = 80 mm', 'height = width / 2', 'corner = 6 mm', 'bore = inputs.d', 'n = inputs.k', 'tilt = 40 deg'] };
const open = (sketch, parameters = PARAMETERS) => { const read = readSizes(sketch, parameters); return { ...readSketch(read.entities, read.dimensions, read.angles), counts: read.counts }; };
const save = model => writeSizes({ entities: writeSketch(model), dims: model.dims, angles: model.angles, counts: model.counts }, new Set(model.keepSizes || []));
const old = () => readSketch(['point a 0mm 0mm', 'point b 60mm 0mm', 'line l a b', 'dim distance a b #0', 'point c 0mm 20mm', 'line m a c', 'dim dy a c #1'], ['60 mm', '20 mm']);

test('names become numbered entries when a sketch opens and names again when it is written', () => {
  const read = readSizes(SKETCH, PARAMETERS), model = open(SKETCH);
  assert.deepEqual(read.entities, ['rectangle r centre O #0 #1', 'fillet f1 r.p1 #2', 'point c 5mm 0mm', 'circle h c 2mm', 'dim diameter h #3', 'offset o -#2 r.s1', 'pattern p circular O %0 @0 h']);
  const parameters = sketchParameters(PARAMETERS, model);
  assert.deepEqual(model.dims.map(text => Number(evalDimension(text, parameters).toFixed(9))), [.08, .04, .006, .005]);
  assert.equal(evalCount(model.counts[0], parameters), 4); assert.ok(Math.abs(evalAngle(model.angles[0], parameters) - 40 * Math.PI / 180) < 1e-12);
  const put = save(model);
  assert.deepEqual(put.entities, SKETCH.entities);
  assert.deepEqual(put.sizes.map(row => `${row.name} = ${row.value}`).sort(), [...SKETCH.sizes].sort());
  assert.deepEqual([put.dims, put.angles, put.counts], [[], [], []]);
});

test('an older sketch keeps its numbers until a size is named', () => {
  const model = old(), changed = withSizeNames(model, setDimension(model, 0, '70 mm'), [], false);
  assert.deepEqual(changed.dims, ['70 mm', '20 mm']);
  const put = save(changed);
  assert.deepEqual([put.entities.filter(text => text.startsWith('dim')), put.dims, put.sizes], [['dim distance a b #0', 'dim dy a c #1'], ['70 mm', '20 mm'], []]);
  const named = withSizeNames(model, renameSize(model, 'dims', 0, 'reach').model, [], false);
  assert.deepEqual(named.dims, ['reach := 60 mm', 'height := 20 mm'], 'then the others are named too');
  assert.deepEqual(save(named).entities.filter(text => text.startsWith('dim')), ['dim distance a b reach', 'dim dy a c height']);
});

test('a new size gets a short name: its own, never a word of the language, a shape or a parameter', () => {
  let model = withSizeNames(null, old(), [], true);
  assert.deepEqual(model.dims, ['length := 60 mm', 'height := 20 mm']);
  const taken = readSketch(['point a 0mm 0mm', 'point width 60mm 0mm', 'line l a width', 'dim dx a width #0'], ['60 mm']);
  assert.deepEqual(withSizeNames(null, taken, [], true).dims, ['width2 := 60 mm']);
  assert.deepEqual(withSizeNames(null, old(), [{ name: 'length', type: 'Length', default: '9 mm' }], true).dims[0], 'length2 := 60 mm');
  const bound = { ...old(), dims: ['inputs.reach', 'tall = 20 mm'] };
  assert.deepEqual(withSizeNames(null, bound, [{ name: 'reach', type: 'Length', default: '60 mm' }], true).dims, ['reach := inputs.reach', 'tall := tall = 20 mm'], 'a size that is a parameter has its name');
  assert.equal(evalDimension('tall := tall = 20 mm'), .02);
  model = withSizeNames(model, addDimension(model, { kind: 'dy', a: 'b', b: 'c' }, '20 mm'), [], true);
  assert.equal(model.dims[2], 'height2 := 20 mm');
  for (const word of ['circular', 'skip', 'fixed', 'a', 'height', '2x', 'two words', 'inputs']) assert.ok(sizeNameProblem(model, word), word);
  assert.equal(sizeNameProblem(model, 'reach'), '');
});

test('a deleted size changes no other, and one that is read elsewhere stays', () => {
  const model = { ...withSizeNames(null, old(), [], true) };
  const index = model.items.findIndex(item => item.t === 'dim'), without = pruneDimensions(removeRule(model, index));
  assert.deepEqual(without.dims, ['height := 20 mm']);
  assert.deepEqual(save(without).entities.filter(text => text.startsWith('dim')), ['dim dy a c height']);
  const read = { ...model, dims: ['length := 60 mm', 'height := length / 3'] };
  assert.deepEqual(pruneDimensions(removeRule(read, index)).dims.sort(), ['height := length / 3', 'length := 60 mm']);
  assert.deepEqual(pruneDimensions(removeRule({ ...model, keepSizes: ['length'] }, index)).dims.sort(), ['height := 20 mm', 'length := 60 mm'], 'plate.sizes.length in another step');
  assert.deepEqual([...sizesToKeep({ entities: ['rectangle r O a b'], sizes: ['a = 1 mm', 'b = 2 mm', 'c = 3 mm'] }, 'plate', 'ex.distance = plate.sizes.a * 2;')].sort(), ['a', 'c']);
});

test('a renamed size is followed by the sizes that read it, from the panel or the box', () => {
  const model = { ...open(SKETCH), keepSizes: ['width'] };
  const box = setDimension(model, 0, 'wide := 80 mm');      // the Name field of the dimension box
  for (const next of [box, renameSize(model, 'dims', 0, 'wide').model]) {
    const named = withSizeNames(model, next, PARAMETERS, true);
    assert.deepEqual(named.dims.slice(0, 2), ['wide := 80 mm', 'height := wide / 2']);
    assert.deepEqual([named.keepSizes, named.renamed], [['wide'], { width: 'wide' }]);
  }
  const twice = withSizeNames(box, setDimension(withSizeNames(model, box, PARAMETERS, true), 0, 'broad := 80 mm'), PARAMETERS, true);
  assert.deepEqual(twice.renamed, { width: 'broad' });
  assert.equal(setDimension(model, 0, '90 mm').dims[0], 'width := 90 mm', 'a new value keeps the name');
  assert.match(nameProblem(model, { index: 0, nameDraft: 'height', text: 'height := 80 mm' }, []), /Another size is called height/);
  assert.equal(nameProblem(model, { index: 0, nameDraft: 'width', text: 'width := 80 mm' }, []), null);
});

test('the dimension box shows the value alone and keeps the name while the value is typed', () => {
  const row = { index: 0, kind: 'dx', text: 'width := 80 mm' };
  assert.equal(shownValue(row), '80 mm');
  assert.equal(fromField(row, '90').text, 'width := 90');
  assert.equal(fromField(row, 'tall = 90 mm').text, 'width := tall = 90 mm');
  assert.equal(shownValue({ fillet: 'p1', text: 'corner := 6 mm' }), '6 mm', 'a box without a Name field too');
});

test('a size that reads a later one is written after it', () => {
  const put = writeSizes({ entities: ['rectangle r O #0 #1'], dims: ['half := whole / 2', 'whole := 60 mm'] });
  assert.deepEqual(put.sizes, [{ name: 'whole', value: '60 mm' }, { name: 'half', value: 'whole / 2' }]);
  assert.deepEqual(put.entities, ['rectangle r O half whole']);
});

test('what draws a sketch outside the editor reads the names, and a size changed there is written by its name', () => {
  const module = { name: 'plate', bindings: { entities: '["rectangle r O width height", "dim dx r.p1 r.p2 width", "dim dy r.p1 r.p4 height"]', sizes: '[width = 80 mm, height = width / 2]' } };
  const read = numberedBindings(module.bindings);
  assert.deepEqual([read.entities, read.dimensions], ['["rectangle r O #0 #1", "dim dx r.p1 r.p2 #0", "dim dy r.p1 r.p4 #1"]', '[width := 80 mm, height := (80 mm) / 2]']);
  const shown = sketchDrawing(module, { origin: [0, 0, 0], normal: [0, 0, 1] }, { points: { 'r.p1': [0, 0], 'r.p2': [.08, 0], 'r.p3': [.08, .04], 'r.p4': [0, .04] }, samples: {} }).dims.map(row => row.text);
  assert.deepEqual(shown, ['width = 80 mm', 'height = 40 mm']);
  const [pill, formula] = sketchPillRows(module);
  assert.deepEqual([pill.text, pill.editable, formula.editable], ['80 mm', true, false]);
  assert.deepEqual(pillEditBindings(pill, '90', [module], 'mm'), { name: 'plate', bindings: { sizes: '[width = 90 mm, height = width / 2]' } });
  assert.equal(numberedBindings({ entities: '["a"]' }).entities, '["a"]');
});

test('the editor opens, names and writes sizes, and the panel renames them', () => {
  const editor = readSource(new URL('./src/sketch/SketchEditor.jsx', import.meta.url), 'utf8'), workspace = readSource(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8'), panel = readSource(new URL('./src/sketch/SketchProperties.jsx', import.meta.url), 'utf8');
  assert.match(editor, /readSizes\(session, docParameters\)/); assert.match(editor, /next = withSizeNames\(live\.current\.model, next, sizeParameters\.current, sizesNamed\.current\)/); assert.match(editor, /writeSizes\(\{ entities/);
  assert.match(workspace, /sizes: listItems\(module\.bindings\.sizes\)/); assert.match(workspace, /sizes: out\.sizes, renamed: out\.renamed/);
  assert.match(panel, /<h4>Sizes<\/h4>/); assert.match(panel, /sizeNameField\('dims'/);
});
