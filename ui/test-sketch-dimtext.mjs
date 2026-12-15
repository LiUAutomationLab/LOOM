// audit DM-089, DM-093, DM-095: a dimension's tolerance, text before and after, and decimals
import test from 'node:test';
import assert from 'node:assert/strict';
import { readSketch, writeSketch, addDimension } from './src/sketch/sketchModel.js';
import { noteBoxPlace, noteProblem, setNote, typedTolerance, writtenDimension } from './src/sketch/sketchDimText.js';
import { dressed, splitTolerance, toleranceWithUnit } from './src/toleranceText.js';
import { dimFields } from './src/sketch/sketchDimBox.js';

const entities = ['point a 0mm 0mm fixed', 'point b 60mm 0mm', 'dim dx a b #0 at 0mm 12mm flip tol:+0.1_-0.05 pre:2X suf:THRU_ALL dec:2', 'ref distance a b tol:basic'];
test('the words are read, written back the same, and kept when a dimension changes kind', () => {
  const model = readSketch(entities, ['60 mm']);
  assert.deepEqual(model.items[2].note, { dec: '2', suf: 'THRU ALL', pre: '2X', tol: '+0.1 -0.05' });
  assert.equal(model.items[2].flip, true);
  assert.deepEqual(writeSketch(model), entities);
  assert.deepEqual(dimFields(model.items[2]).note, model.items[2].note);
});
test('shown as on a drawing', () => {
  assert.equal(dressed('25 mm', { tol: 'H7', pre: '2X', suf: 'THRU' }), '2X 25 mm H7 THRU');
  assert.equal(dressed('60 mm', { tol: 'basic' }), '[60 mm]');
  assert.equal(dressed('60 mm', undefined), '60 mm');
});
test('a tolerance typed after the size', () => {
  assert.deepEqual(splitTolerance('60 mm +/- 0.1'), { size: '60 mm', tolerance: '± 0.1' });
  assert.deepEqual(splitTolerance('60±0.1'), { size: '60', tolerance: '±0.1' });
  assert.deepEqual(splitTolerance('25 H7'), { size: '25', tolerance: 'H7' });
  assert.deepEqual(splitTolerance('60 mm +0.2/-0.1'), { size: '60 mm', tolerance: '+0.2/-0.1' });
  for (const text of ['60 mm', '60 + 0.2 - 0.1', 'w = 40 mm', 'inputs.w / 2', '40/2', '5 ft - 6 in', 'a1 + b2', '1 3/8 in']) assert.deepEqual(splitTolerance(text), { size: text, tolerance: '' }, text);
  assert.equal(typedTolerance('w = 25 mm g6').tolerance, 'g6');
  const before = readSketch(entities.slice(0, 2), []), after = addDimension(before, { kind: 'dx', a: 'a', b: 'b' }, '60 mm');
  assert.equal(writtenDimension(before, after, {}), 2);
});
test('the document unit is written out, and a note can be taken away', () => {
  assert.equal(toleranceWithUnit('±0.005', 'in'), '±0.005 in');
  assert.equal(toleranceWithUnit('H7', 'in'), 'H7');
  const model = readSketch(entities, ['60 mm']), none = setNote(model, 2, { tol: '', pre: ' ', suf: '', dec: '' }, 'mm');
  assert.equal(none.items[2].note, undefined);
  assert.equal(noteProblem({ pre: 'a_b' }) !== '', true);
  assert.equal(noteProblem({ dec: '9' }) !== '', true);
});

test('a tolerance nobody can read is told in the box, and what the kernel reads is let through', () => {
  for (const tol of ['', 'H7', 'js6', '±0.2', '+/-0.1', '+0.2 -0.1', '+0.2/-0.1', '0, -0.021', '59.9..60.1', '59.9 to 60.1 mm', 'min', 'basic', '0,1', '+0.005 -0.005 in', '1 deg']) assert.equal(noteProblem({ tol }), '', tol);
  for (const tol of ['0.2/', 'H', 'about 1', '+-', '0.1..']) assert.match(noteProblem({ tol }), /is no tolerance MT can read/, tol);
});

test('the Tolerance and text box is all on the drawing for a size near the bottom', () => {
  const place = noteBoxPlace({ x: 700, y: 460 }, { w: 760, h: 470 });
  assert.deepEqual([place.left, place.top], [510, 140]);
  assert.equal(noteBoxPlace({ x: 10, y: 200 }, { w: 760, h: 250 }).maxHeight, 234);
});
