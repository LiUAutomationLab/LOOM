// Audit PF-011 (2026-12-08): a new feature opens with the values the last one of its type was given; picks are never kept, and a value the
// panel opened with is never replaced. Run: node test-last-used.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { forgetValues, recalledValues, rememberValues, rememberedRows } from './src/lastUsed.js';

const memory = () => { const data = new Map(); return { getItem: key => (data.has(key) ? data.get(key) : null), setItem: (key, value) => data.set(key, String(value)), removeItem: key => data.delete(key) }; };
const FILLET = 'Geometry.Operations.FilletEdges';
const ROWS = [
  { name: 'solid', type: 'Solid' }, { name: 'radius', type: 'Length' }, { name: 'selector', type: 'String' },
  { name: 'corner', type: 'String', domain: { options: ['automatic', 'rolling ball', 'miter'] } }, { name: 'tangentChain', type: 'Boolean' },
  { name: 'at', type: 'List<Point>' }, { name: 'label', type: 'String' }, { name: 'reverse', type: 'Boolean' }, { name: 'count', type: 'Integer' },
];
const picks = name => name === 'at';

test('only typed values are kept: no picks, references, free text or the side of a pick', () => {
  assert.deepEqual(rememberedRows(ROWS, picks).map(row => row.name), ['radius', 'corner', 'tangentChain', 'count']);
});

test('the values a feature was inserted with come back for the next one of its class', () => {
  const storage = memory();
  rememberValues(FILLET, rememberedRows(ROWS, picks), { solid: 'box1.solid', radius: '3 mm', corner: '"miter"', tangentChain: 'false', count: 'n', at: '[Pick(1,2,3)]' }, storage);
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), {}, storage), { radius: '3 mm', corner: '"miter"', tangentChain: 'false' });   // `n` is an expression: not kept
  assert.deepEqual(recalledValues('Geometry.Operations.ChamferEdges', rememberedRows(ROWS, picks), {}, storage), {});   // per class
});

test('a value the panel opened with is never replaced', () => {
  const storage = memory();
  rememberValues(FILLET, rememberedRows(ROWS, picks), { radius: '3 mm', corner: '"miter"' }, storage);
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), { radius: '8 mm' }, storage), { corner: '"miter"' });
});

test('a remembered length is restated in the document units', () => {
  const storage = memory();
  rememberValues(FILLET, rememberedRows(ROWS, picks), { radius: '3 mm' }, storage);
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), {}, storage, text => `${text} (in)`), { radius: '3 mm (in)' });
});

test('a broken or missing store gives nothing, and forget clears it', () => {
  const storage = memory();
  storage.setItem('mt.lastUsed', '{not json');
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), {}, storage), {});
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), {}, null), {});
  rememberValues(FILLET, rememberedRows(ROWS, picks), { radius: '3 mm' }, storage);
  forgetValues(storage);
  assert.deepEqual(recalledValues(FILLET, rememberedRows(ROWS, picks), {}, storage), {});
});

test('the insert panel fills empty rows before sizing from the model, and remembers on OK', () => {
  const form = readFileSync(new URL('./src/ModuleForm.jsx', import.meta.url), 'utf8');
  assert.match(form, /const recalled = recalledValues\(module\.class, rememberedRows\(/);
  assert.match(form, /filter\(row => row\.type === 'Length' && !String\(next\[row\.name\]/);     // the model-scale size only for rows still empty
  assert.match(form, /if \(inserting\) \{ if \(info && !info\.component\) rememberValues\(module\.class/);
});
