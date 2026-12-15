// Text along a curve (audit SK-025), {size} in the words (SK-026), single lines (SK-027), and a polygon's sides afterwards (SK-016).
import assert from 'node:assert/strict';
import test from 'node:test';
import { addPolygon, emptySketch, edgesOf, readSketch, removeSelected, writeSketch } from './src/sketch/sketchModel.js';
import { polygonOf, setSides, shapeEdit, sidesOf } from './src/sketch/sketchShapeEdit.js';
import { readSizes, renameSize, sizeRows, writeSizes } from './src/sketch/sketchSizes.js';
import { editText, filledRows, onCurve, textAt } from './src/sketch/sketchText.js';
import { CLICK_TOOLS } from './src/sketch/sketchTools.js';
import { contextItems } from './src/sketch/sketchMenus.js';

const PARAMETERS = [{ name: 'depth', type: 'Length', default: '12.5 mm' }, { name: 'part', type: 'String', default: '"A-12"' }, { name: 'many', type: 'Integer', default: '5' }];
const opened = sketch => { const read = readSizes(sketch, PARAMETERS); return { ...readSketch(read.entities, read.dimensions, read.angles), ...(read.counts?.length ? { counts: read.counts } : {}), ...(read.words ? { words: read.words } : {}) }; };
const saved = model => writeSizes({ entities: writeSketch(model), dims: model.dims, angles: model.angles, counts: model.counts, words: model.words });

test('a text shows a size and a parameter: the solver gets the words, the file keeps the names', () => {
  const model = opened({ entities: ['point p 0 0', 'text T1 p high "{part} {width} x{many}"', 'circle c p width'], sizes: ['high = 5 mm', 'width = 80 mm', 'many = 4', 'part = inputs.part'] });
  assert.deepEqual(filledRows(model, PARAMETERS)[1], 'text T1 p #0 "A-12 80 mm x4"');
  const out = saved(model);
  assert.equal(out.entities[1], 'text T1 p high "{part} {width} x{many}"');
  assert.deepEqual(out.sizes.map(row => `${row.name} = ${row.value}`), ['high = 5 mm', 'width = 80 mm', 'many = 4', 'part = inputs.part']);
  const named = renameSize(model, 'words', 0, 'number').model;
  assert.equal(saved(named).entities[1], 'text T1 p high "{number} {width} x{many}"');
  assert.deepEqual(sizeRows(named).at(-1), { list: 'words', index: 0, name: 'number', value: 'inputs.part' });
});
test('the Text tool brings in a parameter named in the words, and refuses a name nothing has', () => {
  const ask = CLICK_TOOLS.text.make(readSketch(['point p 0 0']), [{ point: 'p' }], { parameters: PARAMETERS });
  const made = ask.finish(readSketch(['point p 0 0']), { text: 'No {part}, {depth}', height: '4', single: true });
  assert.deepEqual([made.words, made.dims, writeSketch(made)[1]], [['part := inputs.part'], ['depth := inputs.depth'], 'text T1 p 4mm "No {part}, {depth}" font "Single line"']);
  assert.match(ask.finish(readSketch(['point p 0 0']), { text: '{dept}', height: '4' }).error, /called dept/);
  assert.match(ask.finish(readSketch(['point p 0 0']), { text: 'A', height: 'x' }).error, /not a height/);
});
test('a click on a curve: the letters read from left to right there, on the side it is on', () => {
  const ring = readSketch(['point c 0 0', 'circle k c 50mm']), at = (u, v) => onCurve(ring, 'k', [u, v]);
  assert.deepEqual([at(0, 0.06).reverse, at(0, 0.06).below], [true, false]);       // the top, outside: clockwise, standing on the rim
  assert.deepEqual([at(0, 0.04).reverse, at(0, 0.04).below], [true, true]);        // the top, inside: hanging from it
  assert.deepEqual([at(0, -0.06).reverse, at(0, -0.06).below], [false, true]);     // the bottom, outside: upright below it
  assert.ok(Math.abs(at(0, 0.06).at - 0.05 * Math.PI * 1.5) < 1e-12);
  const line = readSketch(['point a 100mm 0', 'point b 0 0', 'line l a b']), on = onCurve(line, 'l', [0.03, 0.002]);
  assert.deepEqual([on.reverse, on.below, Number(on.at.toFixed(6))], [true, false, 0.03]);
  const make = CLICK_TOOLS['text:path'].make(ring, [{ edge: 'k', world: [0, 0.06] }], { parameters: [] });
  assert.equal(writeSketch(make.finish(ring, { text: 'DIAL', height: '5', align: 'both' })).at(-1), 'text T1 c 5mm "DIAL" align both path k reverse at 270deg');
  assert.equal(writeSketch(make.finish(ring, { text: 'DIAL', height: '5', align: 'left' })).at(-1), 'text T1 c 5mm "DIAL" path k reverse at 270deg');
});
test('Edit text changes the words and the rest of the statement stays', () => {
  const model = readSketch(['point c 0 0', 'circle k c 50mm', 'text T1 c 5mm "OLD" italic align both spacing 1.2 path k reverse at 3mm'], []);
  model.made = { parts: {}, written: {} };
  assert.equal(shapeEdit(model, 'T1.g2'), 'Edit text');
  const ask = editText(model, 'T1.g2', []);
  const start = Object.fromEntries(ask.ask.map(field => [field.key, field.value]));
  assert.deepEqual(start, { text: 'OLD', height: '5 mm', single: false, font: '', align: 'both', reverse: true });
  assert.equal(writeSketch(ask.finish(model, start)).at(-1), 'text T1 c 5mm "OLD" align both italic spacing 1.2 path k reverse at 3mm');
  assert.equal(writeSketch(ask.finish(model, { ...start, text: 'NEW', height: '6', align: 'left', reverse: false })).at(-1), 'text T1 c 6mm "NEW" italic spacing 1.2 path k at 3mm');
});

const regular = (model, found) => found.lines.every((line, i) => line.b === found.lines[(i + 1) % found.lines.length].a);
test('a drawn polygon gets more or fewer sides and keeps its first side and its size', () => {
  const six = addPolygon(emptySketch(), [0, 0], [0.01, 0], 6), first = edgesOf(six).find(row => row.t === 'line').name;
  assert.equal(sidesOf(six, polygonOf(six, first)), '6');
  for (const count of [3, 4, 5, 8, 12]) {
    const { model } = setSides(six, first, String(count)), found = polygonOf(model, first);
    assert.equal(found.lines.length, count); assert.ok(regular(model, found)); assert.equal(found.lines[0].name, first);
    const points = model.items.filter(row => row.t === 'point');
    assert.equal(points.length, count + 1, 'no corner is left over');
    assert.equal(model.items.filter(row => row.t === 'equal').length, count - 1);
    assert.equal(model.items.filter(row => row.t === 'online').length, count);
    for (const corner of found.corners) { const p = points.find(row => row.name === corner); assert.ok(Math.abs(Math.hypot(p.u, p.v) - 0.01) < 1e-9); }
  }
  assert.match(setSides(six, first, '2').error, /3 to 64/);
});
test('the sides of a polygon follow a parameter', () => {
  const six = addPolygon(emptySketch(), [0, 0], [0.01, 0], 6), ring = edgesOf(six).find(row => row.t === 'circle').name, first = edgesOf(six).find(row => row.t === 'line').name;
  const sized = { ...six, dims: ['across := 20 mm'], items: [...six.items, { t: 'dim', kind: 'diameter', edge: ring, value: '#0' }] };
  const { model } = setSides(sized, first, 'many', PARAMETERS);
  assert.deepEqual([model.counts, model.dims, writeSketch(model).at(-1)], [['inputs.many'], ['across := 20 mm'], 'polygon G1 p1 %0 #0*0.5 inscribed 0']);
  assert.equal(edgesOf(model).filter(row => row.t === 'line').length, 0);
  const again = setSides(model, 'G1.s1', '7', PARAMETERS).model;
  assert.equal(writeSketch(again).at(-1), 'polygon G1 p1 7 #0*0.5 inscribed 0');
  assert.match(setSides({ ...sized, items: [...sized.items, { t: 'horizontal', refs: [first] }] }, first, 'many', PARAMETERS).error, /Take them out first/);
});

test('a letter is found under the pointer, and deleting it takes the text and its point with it', () => {
  const model = readSketch(['point p 10mm 0', 'text T1 p 5mm "O"', 'circle k O 20mm']);
  const ring = r => Array.from({ length: 25 }, (_, i) => [0.012 + r * Math.cos(i * Math.PI / 12), 0.002 + r * Math.sin(i * Math.PI / 12)]), samples = { 'T1.g1': ring(0.002) };
  assert.equal(textAt(model, samples, [0.012, 0.002]), 'T1');
  assert.equal(textAt(model, samples, [0.0145, 0.002]), null);
  assert.equal(textAt(model, samples, [0.0145, 0.002], 0.001), 'T1', 'close to a stroke counts');
  const [letter] = Object.keys(samples).filter(key => key.startsWith('T1.g')), copy = { [`pt1.2.${letter}`]: samples[letter].map(([u, v]) => [u + 0.1, v]) };
  assert.equal(textAt(model, copy, [0.112, 0.002]), 'T1', 'a letter of a copy is the text that is copied');
  assert.equal(textAt(model, { 'XT1.g1': copy[`pt1.2.${letter}`] }, [0.112, 0.002]), null);
  assert.deepEqual(writeSketch(removeSelected(model, new Set(['e:T1']))), ['circle k O 20mm']);
  const labels = contextItems({ target: { kind: 'edge', name: 'T1' }, words: true, edit: 'Edit text' }).map(item => item.label);
  assert.ok(labels.includes('Edit text') && !labels.includes('Select chain') && !labels.includes('Make construction'), String(labels));
});
