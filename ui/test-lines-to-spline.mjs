// Lines to spline: a chain of lines and splines becomes one spline; points that do not shape it can be dropped. Run: node test-lines-to-spline.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { linesToSpline, readSketch as parseSketch, writeSketch } from './src/sketch/sketchModel.js';

const model = parseSketch([
  'point a 0 0', 'point b 0.01 0.0001', 'point c 0.02 0.0003', 'point d 0.03 0.0006', 'point e 0.04 0.0010', 'point f 0.05 0.0100', 'point g 0.06 0.0300',
  'line l1 a b', 'spline s1 b c d e', 'line l2 e f', 'line l3 f g', 'circle k1 a 0.002',
]);

test('a chain of lines and a spline becomes one spline through every point', () => {
  const made = linesToSpline(model, ['l1', 's1', 'l2', 'l3']);
  const lines = writeSketch(made.model);
  assert.ok(lines.includes('spline s1 a b c d e f g') || lines.some(line => /^spline \w+ a b c d e f g$/.test(line)), lines.join('\n'));
  assert.ok(!lines.some(line => /^line /.test(line)), 'the lines are gone');
  assert.ok(lines.includes('circle k1 a 2mm'), 'other shapes stay');
  assert.equal(made.dropped, 0);
});

test('with a tolerance the points that do not shape it go, and the ends stay', () => {
  const made = linesToSpline(model, ['l1', 's1', 'l2', 'l3'], 0.0005);
  const spline = writeSketch(made.model).find(line => line.startsWith('spline'));
  assert.match(spline, /^spline \w+ a .* g$/);
  assert.ok(made.dropped > 0 && made.kept >= 3, JSON.stringify(made));
  assert.ok(!writeSketch(made.model).some(line => line === 'point c 20mm 0.3mm'), 'a dropped point nothing else uses goes');
});

test('chains it cannot join are refused with the reason', () => {
  assert.match(linesToSpline(model, ['l1', 'l3']).error, /not one connected chain/);
  assert.match(linesToSpline(model, ['k1']).error, /only lines and splines/);
  assert.match(linesToSpline(model, ['l1']).error, /two or more/);
});
