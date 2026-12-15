// Runs of dimensions from a slanted line, and to the side of a circle (gap audit 2026-12-13, DM-027)
import assert from 'node:assert/strict';
import test from 'node:test';
import { dimBase, edgesOf, readSketch, writeItem } from './src/sketch/sketchModel.js';
import { ORDINATE_STRAIGHT, isSlanted, lineStep } from './src/sketch/sketchRuns.js';

// a line at 45 degrees, two more parallel to it 10 and 25 mm away, a hole 40 mm away with a 5 mm radius, and an upright line
const off = mm => `${(mm * Math.SQRT1_2).toFixed(9)}mm`, down = mm => `-${off(mm)}`;
const model = readSketch(['point a 0mm 0mm', 'point b 30mm 30mm', 'line z a b', `point c ${off(10)} ${down(10)}`, `point d ${off(60)} ${off(40)}`, 'line p c d', `point e ${off(25)} ${down(25)}`, `point f ${off(75)} ${off(25)}`, 'line q e f',
  `point k ${off(40)} ${down(40)}`, 'circle h k 5mm', 'point u 90mm 0mm', 'point w 90mm 40mm', 'line up u w']);
const edge = name => edgesOf(model).find(row => row.name === name), run = { line: 'z', last: { line: 'z' }, row: null, count: 0 }, write = metres => `${(metres * 1000).toFixed(3)} mm`;
const go = (mode, ...picks) => picks.reduce((state, pick) => { const made = lineStep(state.model, state.run, mode, pick, { step: 0.004, spots: [], write }); return made.problem ? { ...state, problem: made.problem } : made; }, { model, run });

test('which lines are slanted', () => { assert.deepEqual(['z', 'up', 'h'].map(name => isSlanted(model, edge(name))), [true, false, false]); });
test('baseline: each from the first line, one row further out', () => {
  const { model: made } = go('baseline', { edge: edge('p') }, { edge: edge('q') }, { edge: edge('h') }), dims = made.items.filter(item => item.t === 'dim');
  assert.deepEqual(made.dims, ['10.000 mm', '25.000 mm', '40.000 mm']);
  assert.deepEqual(dims.map(item => writeItem(item).split(' at ')[0]), ['dim between z p #0', 'dim between z q #1', 'dim gap k z #2']);
  const rows = dims.map(item => { const base = dimBase(made, item); return (base[0] + item.at[0] + base[1] + item.at[1]) * Math.SQRT1_2; });      // along the line
  assert.ok(Math.abs(rows[1] - rows[0] - 0.004) < 1e-7 && Math.abs(rows[2] - rows[1] - 0.004) < 1e-7, rows.join(' '));
});
test('chain: each from the one before, and a point needs a line before it', () => {
  const { model: made, problem } = go('chain', { edge: edge('p') }, { edge: edge('q') }, { edge: edge('h') });
  assert.deepEqual([made.dims, problem], [['10.000 mm', '15.000 mm', '15.000 mm'], undefined]);
  assert.match(go('chain', { point: { name: 'k' } }, { point: { name: 'e' } }).problem, /after a line/);
  assert.equal(writeItem(go('chain', { edge: edge('h') }, { edge: edge('q') }).model.items.at(-1)).split(' at ')[0], 'dim gap k q #1');
});
test('Shift goes to the side of the circle that was clicked', () => {
  const near = go('baseline', { edge: edge('h'), shift: true, world: [0.025, -0.025] }), far = go('baseline', { edge: edge('h'), shift: true, world: [0.032, -0.032] });
  assert.deepEqual([near.model.dims[0], far.model.dims[0]], ['35.000 mm', '45.000 mm']);
  assert.match(writeItem(near.model.items.at(-1)), /^dim gap k z #0 condition min h at /);
  assert.equal(readSketch([writeItem(far.model.items.at(-1))]).items[0].arcs[0].condition, 'max');
});
test('what cannot be measured is said', () => {
  assert.match(go('baseline', { edge: edge('up') }).problem, /not parallel/);
  assert.match(go('baseline', { edge: edge('z') }).problem, /measured from/);
  assert.equal(go('ordinate', { edge: edge('p') }).problem, ORDINATE_STRAIGHT);
});
