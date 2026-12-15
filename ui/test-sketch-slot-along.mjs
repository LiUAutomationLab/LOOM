// A slot round what is drawn (audit SK-014): statements only; tests/test_sketch_slot_along.py measures the areas.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { nameSizes } from './src/sketch/sketchSizes.js';
import { CLICK_TOOLS } from './src/sketch/sketchTools.js';

const slot = (rows, edge, width = '6', selection = new Set()) => { const ask = CLICK_TOOLS['slot:along'].make(readSketch(rows), [{ edge }], { selection, parameters: [{ name: 'wide', type: 'Length', default: '6 mm' }] }); return ask.finish(readSketch(rows), { width }); };
test('one click takes the chain; the shapes become construction and the width is one size', () => {
  const made = slot(['point a 0 0', 'point b 40mm 0', 'point c 40mm 30mm', 'line l a b', 'line k b c'], 'l');
  assert.deepEqual([writeSketch(made).slice(-2), made.dims, nameSizes(made).dims], [['offset S1 #0*0.5 l k symmetric caparc', 'construction l k'], ['6 mm'], ['slot_width := 6 mm']]);
  assert.deepEqual(slot(['point a 0 0', 'point b 40mm 0', 'line l a b'], 'l', 'wide').dims, ['inputs.wide']);
});
test('a closed outline gets no round ends, a spline does', () => {
  assert.equal(writeSketch(slot(['point a 0 0', 'point b 40mm 0', 'point c 40mm 30mm', 'line l a b', 'line k b c', 'line m c a'], 'k')).at(-2).split(' symmetric')[1], '');
  assert.equal(writeSketch(slot(['circle k O 20mm'], 'k')).at(-2), 'offset S1 #0*0.5 k symmetric');
  assert.equal(writeSketch(slot(['point a 0 0', 'point b 20mm 10mm', 'point c 40mm 0', 'spline s a b c'], 's')).at(-2), 'offset S1 #0*0.5 s symmetric caparc');
  assert.match(slot(['circle k O 20mm'], 'k', 'x').error, /not a width/);
});
