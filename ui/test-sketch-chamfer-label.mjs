import assert from 'node:assert/strict';
import test from 'node:test';
import { chamferRef, readSketch, writeSketch, removeSelected } from './src/sketch/sketchModel.js';
import { CLICK_TOOLS as TOOLS } from './src/sketch/sketchTools.js';

const base = () => readSketch(['point a 0mm 0mm', 'point b 20mm 0mm', 'point c 20mm 20mm', 'line l1 a b', 'line l2 b c'], []);
const made = (mode, answers) => {
  const def = TOOLS.chamfer, step = def.make(base(), [{ point: 'b' }], { mode });
  return step.finish(base(), answers);
};

test('a chamfer keeps its distance as an entry of the dimensions list, so it has a size to show and edit', () => {
  const m = made('equal', { d: '3 mm' });
  assert.deepEqual(m.dims, ['3 mm']);
  const item = m.items.find(row => chamferRef(row));
  assert.deepEqual(chamferRef(item), { name: 'ch1', indexes: [0], angle: null });
  assert.ok(writeSketch(m).some(text => text === 'chamfer ch1 b #0'));
});

test('two distances are two entries; an angle chamfer keeps the angle in the statement', () => {
  const two = made('two', { d: '3', d2: '4 mm' });
  assert.deepEqual(two.dims, ['3 mm', '4 mm']);
  assert.deepEqual(chamferRef(two.items.find(row => chamferRef(row))).indexes, [0, 1]);
  const angle = made('angle', { d: '3', angle: '30' });
  assert.ok(writeSketch(angle).some(text => text === 'chamfer ch1 b #0 angle 30'));
  assert.equal(chamferRef(angle.items.find(row => chamferRef(row))).angle, 30);      // the label shows it: Chamfer 3 mm × 30°
});

test('deleting the chamfer drops its entries, and another dimension closes up its number', () => {
  const m = made('equal', { d: '3 mm' });
  const withDim = { ...m, dims: ['7 mm', ...m.dims], items: m.items.map(row => chamferRef(row) ? { ...row, text: 'chamfer ch1 b #1' } : row) };
  assert.deepEqual(chamferRef(withDim.items.find(row => chamferRef(row))).indexes, [1]);
  const gone = removeSelected(withDim, new Set([`r:${withDim.items.findIndex(row => chamferRef(row))}`]));
  assert.deepEqual(gone.dims, []);
});
