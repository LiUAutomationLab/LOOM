import assert from 'node:assert/strict';
import { test } from 'node:test';
import { edgesOf, readSketch } from './src/sketch/sketchModel.js';
import { addStatements, dynamicMirror } from './src/sketch/sketchTools.js';

const start = readSketch(['point p 0 -0.1', 'point q 0 0.1', 'line axis p q']);
const names = model => new Set(edgesOf(model).map(edge => edge.name));

test('a new edge gets one linked twin across the line; the twin and the line are left alone afterwards', () => {
  let seen = names(start);
  const drawn = addStatements(start, ['point a 0.02 0', 'point b 0.05 0.03', 'line l1 a b']);
  const out = dynamicMirror(drawn, 'axis', seen);
  assert.equal(out.gone, false);
  assert.equal(edgesOf(out.model).filter(edge => edge.t === 'line').length, 3, 'axis, l1 and one twin');
  const symmetric = out.model.items.filter(item => item.t === 'symmetric');
  assert.equal(symmetric.length, 2, 'both ends are tied by symmetric rules');
  assert.ok(symmetric.every(item => item.line === 'axis'));
  const again = dynamicMirror(out.model, 'axis', out.seen);
  assert.equal(again.model, out.model, 'nothing new: nothing added (no twin of a twin)');
  const more = dynamicMirror(addStatements(again.model, ['point c 0.03 -0.04', 'line w9 b c']), 'axis', again.seen);
  assert.equal(edgesOf(more.model).filter(edge => edge.t === 'line').length, 5);
});

test('circles are mirrored and keep their radius; a deleted mirror line ends the mode', () => {
  const drawn = addStatements(start, ['point c 0.04 0', 'circle k c 0.01']);
  const out = dynamicMirror(drawn, 'axis', names(start));
  assert.equal(edgesOf(out.model).filter(edge => edge.t === 'circle').length, 2);
  assert.ok(out.model.items.some(item => item.t === 'equal'));
  const gone = dynamicMirror(readSketch(['point a 0 0', 'point b 1 0', 'line l a b']), 'axis', new Set());
  assert.equal(gone.gone, true);
});
