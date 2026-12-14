import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readSketch, writeSketch, offsetsOf, isConstruction } from './src/sketch/sketchModel.js';
import { chainFrom, madeConstruction, offsetStatement, offsetWords } from './src/sketch/sketchTools.js';

// Offset options (SolidWorks Bi-directional, Cap ends, Select chain) map onto the solver's `symmetric`, `capline` and `caparc` words.
const open = readSketch(['point a 0 0', 'point b 0.04 0', 'point c 0.04 0.03', 'point d 0.1 0.03', 'line l1 a b', 'line l2 b c', 'line l3 c d', 'point e 0.04 0.05', 'line l4 c e']);
const text = model => (Array.isArray(writeSketch(model)) ? writeSketch(model) : writeSketch(model).entities).find(line => line.startsWith('offset'));

test('words follow the options; a cap implies both sides', () => {
  assert.deepEqual(offsetWords({}), []);
  assert.deepEqual(offsetWords({ both: true }), ['symmetric']);
  assert.deepEqual(offsetWords({ both: true, cap: 'line' }), ['symmetric', 'capline']);
  assert.deepEqual(offsetWords({ cap: 'arc' }), ['symmetric', 'caparc']);
});

test('the statement carries the words after the chain and still reads back as an offset', () => {
  const made = offsetStatement(open, ['l1', 'l2'], '3 mm', { both: true, cap: 'arc' });
  assert.match(text(made), /^offset of1 #0 l1 l2 symmetric caparc$/);
  const [row] = offsetsOf(made);
  assert.deepEqual(row.edges, ['l1', 'l2']);
  assert.equal(offsetsOf(offsetStatement(open, ['l1'], '3 mm'))[0].edges.length, 1);
  assert.match(text(offsetStatement(open, ['l1'], '3 mm')), /^offset of1 #0 l1$/);
});

test('Base geometry as construction marks the offset shapes and nothing else', () => {
  const lines = model => { const written = writeSketch(model); return Array.isArray(written) ? written : written.entities; };
  const made = offsetStatement(open, ['l1', 'l2'], '3 mm', { baseConstruction: true });
  assert.ok(lines(made).some(line => line === 'construction l1 l2'), lines(made).join('\n'));
  assert.ok(isConstruction(made, 'l1') && isConstruction(made, 'l2') && !isConstruction(made, 'l3'));
  assert.equal(offsetsOf(made).length, 1, 'the offset is still there');
  const again = madeConstruction(madeConstruction(open, ['l1']), ['l1', 'nope']);       // already construction, or not an edge: not marked again
  assert.equal(lines(again).filter(line => line.startsWith('construction')).length, 1);
  assert.equal(madeConstruction(open, ['nope']), open);
  assert.ok(!lines(offsetStatement(open, ['l1'], '3 mm')).some(line => line.startsWith('construction')), 'off by default');
});

test('Select chain follows joined lines and stops at a junction of three', () => {
  assert.deepEqual(chainFrom(open, ['l1']).sort(), ['l1', 'l2']);
  assert.deepEqual(chainFrom(open, ['l3']), ['l3']);
  assert.deepEqual(chainFrom(open, []), []);
});
