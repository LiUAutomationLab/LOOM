import assert from 'node:assert/strict';
import test from 'node:test';
import { cellLabel, gridForView, groundReach, lengthLabel, niceStep, niceStepIn, softGridLines } from './src/gridExtent.js';

test('the cell is a whole 1, 2 or 5 times a power of ten and follows the zoom', () => {
  for (const wanted of [0.00037, 0.02, 0.7, 1, 3.4, 18, 640, 12000]) {
    const step = niceStep(wanted);
    assert.match(String(step / 10 ** Math.floor(Math.log10(step) + 1e-9)).slice(0, 1), /^[125]$/, `${step} is 1, 2 or 5 times a power of ten`);
    assert.ok(step / wanted < 2.6 && wanted / step < 2.6, `${step} is near ${wanted}`);
  }
  const far = gridForView(0.03), middle = gridForView(0.016), near = gridForView(0.008);   // metres per pixel: zoomed out to zoomed in
  assert.deepEqual([far.step, middle.step, near.step], [2, 1, 0.5]);   // a cell stays about 64 px
});

test('the grid always has 6 to 60 cells a side and covers the model', () => {
  assert.equal(gridForView(0.016, 0).cells, 6);
  assert.ok(gridForView(0.016, 30).half >= 30 * 1.15 - 1e-9);
  assert.equal(gridForView(0.0001, 1000).cells, 60);   // never more than 60 a side, however far the model reaches
  assert.notEqual(gridForView(0.016).key, gridForView(0.03).key);
});

test('reach is measured from the origin, not from the middle of the model', () => {
  assert.equal(groundReach({ isEmpty: () => false, min: { x: 0, z: 0 }, max: { x: 1, z: 0 } }), 1);   // a 1 m line from the origin
  assert.equal(groundReach({ isEmpty: () => true }), 0);
  assert.equal(groundReach({ isEmpty: () => false, min: { x: -3, z: -0.5 }, max: { x: 1, z: 2 } }), 3);
});

test('the cell size reads in metres or millimetres', () => {
  assert.equal(cellLabel(2), '2 m per cell');
  assert.equal(cellLabel(0.5), '500 mm per cell');
  assert.equal(cellLabel(0.02), '20 mm per cell');
});

test('the grid is a definite square that eases out at the edge and has corner ticks', () => {
  const amounts = [];
  const blend = (colour, background, amount) => { amounts.push([colour, amount]); return [colour, amount, background]; };
  const half = 12, grid = softGridLines({ half, cells: 12, step: 1, base: 1, major: 2, background: 9, tick: 7, xAxis: 100, yAxis: 200 }, blend);
  assert.equal(grid.colours.length, grid.positions.length);
  assert.ok(grid.positions.every(Number.isFinite));
  assert.ok(grid.positions.filter((_, i) => i % 3 === 1).every(y => y === 0), 'the grid lies on the ground plane');
  assert.ok(grid.positions.every(value => Math.abs(value) <= half + 1e-9), 'nothing goes past the edge: the area is definite');
  const lineAmounts = amounts.filter(([colour]) => colour !== 7).map(([, amount]) => amount);
  assert.ok(Math.max(...lineAmounts) > 0.8, 'full strength inside');
  assert.ok(Math.min(...lineAmounts) < 0.25, 'eased out at the edge');
  assert.equal(amounts.filter(([colour, amount]) => colour === 7 && amount === 0.8).length, 1);   // the tick colour is blended once, a little under full strength
  assert.ok(amounts.some(([colour]) => colour === 100) && amounts.some(([colour]) => colour === 200), 'the lines through the origin take the axis colours');
  const ticks = grid.positions.length / 6 - 2 * (2 * 12 + 1) * 8;
  assert.equal(ticks, 8, 'two ticks at each of the four corners');
});

test('edge labels read in metres or millimetres', () => {
  assert.equal(lengthLabel(12), '12 m');
  assert.equal(lengthLabel(0.5), '500 mm');
});

import { FRAME_MIN_HALF, frameCornerMarks, frameGridLines, frameHalfTarget, roundedLength } from './src/gridExtent.js';

test('the frame follows the model, not the zoom, and never gets smaller than the minimum', () => {
  assert.equal(frameHalfTarget(0), FRAME_MIN_HALF);
  assert.equal(frameHalfTarget(0.03), FRAME_MIN_HALF);
  assert.ok(Math.abs(frameHalfTarget(10) - 15) < 1e-9);
  assert.ok(frameHalfTarget(11) > frameHalfTarget(10), 'it grows smoothly with the model, with no steps');
  assert.equal(roundedLength(1234), 1200);
  assert.equal(roundedLength(0.0456), 0.046);
});

test('the frame grid is bright at its edge, calm inside, and holds at most 60 lines a side', () => {
  const amounts = [];
  const blend = (colour, background, amount) => { amounts.push([colour, amount]); return [colour, amount, background]; };
  const grid = frameGridLines({ half: 2, step: 0.2, base: 1, major: 2, background: 9, border: 7, xAxis: 100, yAxis: 200 }, blend);
  assert.equal(grid.colours.length, grid.positions.length);
  assert.ok(grid.positions.every(Number.isFinite) && grid.positions.every(value => Math.abs(value) <= 2 + 1e-9), 'nothing passes the frame');
  assert.equal(amounts.filter(([colour]) => colour === 7).length, 1, 'the frame colour is blended once');
  const lines = amounts.filter(([colour]) => colour !== 7).map(([, amount]) => amount);
  assert.ok(Math.max(...lines) <= 0.7 + 1e-9, 'the lines are calm: never above the line strength');
  assert.ok(Math.min(...lines) < 0.2, 'the lines fade out from the origin');
  const segments = grid.positions.length / 6;
  assert.equal(segments, (2 * 10 + 1) * 2 * 6 + 4, '21 lines each way in 6 pieces, plus the four frame edges');
  const deep = frameGridLines({ half: 100, step: 0.01, base: 1, major: 2, background: 9, border: 7 }, blend);
  assert.equal(deep.positions.length / 6, (2 * 60 + 1) * 2 * 6 + 4, 'never more than 60 lines a side');
});

test('the corner marks are two bright strokes at each of the four corners, inside the frame', () => {
  const blend = (colour, background, amount) => [colour, amount, background];
  const marks = frameCornerMarks({ half: 2, step: 0.2, tick: 5, background: 9 }, blend);
  assert.equal(marks.positions.length / 6, 8);
  assert.equal(marks.colours.length, marks.positions.length);
  assert.ok(marks.positions.every(value => Math.abs(value) <= 2 + 1e-9), 'nothing passes the frame');
  assert.ok(marks.positions.some((value, i) => i % 3 === 0 && Math.abs(value) === 2), 'each stroke starts at a corner');
});

test('the cells count in the document unit: whole 1, 2 or 5 of it, labelled in it', () => {
  const inch = 0.0254;
  const step = niceStepIn(0.9, 'in');   // about 35 in wanted
  assert.ok(Math.abs(step / inch - Math.round(step / inch)) < 1e-6 && [1, 2, 5].includes(Number(String(Math.round(step / inch))[0])), `${step} m is a whole 1, 2 or 5 inches`);
  assert.equal(niceStepIn(0.9, 'm'), 1);
  assert.equal(niceStepIn(0.9, 'mm'), 1);   // 900 mm wanted: 1000 mm
  assert.equal(cellLabel(0.0254 * 2, 'in'), '2 in per cell');
  assert.equal(cellLabel(2, 'ft'), '6.56 ft per cell');
  assert.equal(lengthLabel(2.4, 'in'), '94.5 in');
  assert.equal(lengthLabel(2.4, 'm'), '2.4 m');
  assert.equal(lengthLabel(2.4), '2.4 m');   // no unit: the old automatic m / mm
  assert.equal(gridForView(0.016, 0, 64, 'in').step, niceStepIn(0.016 * 64, 'in'));
  assert.ok(Math.abs(roundedLength(0.0254 * 37, 'in') - 0.0254 * 37) < 0.0254 * 1.01);   // 37 in to two digits is 37 in
});
