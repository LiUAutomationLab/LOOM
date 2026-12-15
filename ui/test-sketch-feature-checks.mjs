// Inspect for a kind of feature (audit SK-097), and the equation curve box (SK-023).
import assert from 'node:assert/strict';
import test from 'node:test';
import { featureChecks } from './src/sketch/sketchFeatureChecks.js';
import { readSketch } from './src/sketch/sketchModel.js';
import { angleNumber, equationText } from './src/sketch/sketchP3Commands.js';

const box = ['point a 10mm 0', 'point b 30mm 0', 'point c 30mm 20mm', 'point d 10mm 20mm', 'line l1 a b', 'line l2 b c', 'line l3 c d', 'line l4 d a'];
const said = (rows, use) => featureChecks(readSketch(rows), {}, use).map(row => row.message);
test('a closed outline is right for an extrude and a loft section, and needs a centre line for a revolve', () => {
  assert.deepEqual([said(box, 'extrude'), said(box, 'section')], [[], []]);
  assert.match(said(box, 'revolve')[0], /no centre line/);
  assert.deepEqual(said([...box, 'point p 0 0', 'point q 0 20mm', 'axis x p q'], 'revolve'), []);
  assert.match(said([...box, 'point p 15mm 0', 'point q 15mm 20mm', 'axis x p q'], 'revolve')[0], /both sides of centre line x: l\d reaches 5\S* mm across it at 10/);
  assert.deepEqual(said([...box, 'point p 10mm 0', 'point q 10mm 20mm', 'axis x p q'], 'revolve'), []);      // on the axis is fine
});
test('a path may be open, but is one run with no branches; a section is one outline', () => {
  const path = ['point a 0 0', 'point b 10mm 0', 'point c 10mm 10mm', 'line l a b', 'line k b c'];
  assert.deepEqual(said(path, 'path'), []);
  assert.match(said([...path, 'point d 20mm 0', 'line m b d'], 'path')[0], /3 shapes meet at 10\S*, 0\S* mm/);
  assert.match(said([...path, 'point d 20mm 0', 'point e 30mm 0', 'line m d e'], 'path')[0], /not joined to the rest/);
  assert.match(said([...box, 'circle k O 2mm'], 'section')[0], /2 separate outlines/);
  assert.equal(said(path, 'extrude').length, 2);
});
test('an equation curve: 2*pi is a full turn, and y from x when x is left empty', () => {
  assert.deepEqual(['2*pi', 'pi/2', '-pi', '0.5', 'x'].map(angleNumber), [2 * Math.PI, Math.PI / 2, -Math.PI, 0.5, NaN]);
  assert.equal(equationText('eq1', { x: '20*cos(t)', y: '10*sin(t)', t0: '0', t1: '2*pi', n: '48' }, 'mm'), 'equation eq1 0 6.283185307179586 48 "(20*cos(t))*0.001" "(10*sin(t))*0.001"');
  assert.equal(equationText('eq1', { x: '', y: 'x**2/40', t0: '-20', t1: '20', n: '30' }, 'mm'), 'equation eq1 -20 20 30 "x**2/40" unit mm');
});
