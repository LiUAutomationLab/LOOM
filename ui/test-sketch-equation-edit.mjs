// An equation curve opened again with what was typed, and its points kept out of the way (hand trial 2026-12-14).
import assert from 'node:assert/strict';
import test from 'node:test';
import { readSketch, writeSketch } from './src/sketch/sketchModel.js';
import { nearestPointOf } from './src/sketch/sketchInput.js';
import { alongEquations } from './src/sketch/sketchEquation.js';
import { editShape, shapeEdit } from './src/sketch/sketchShapeEdit.js';

const change = (text, answers) => { const model = readSketch([text]), box = editShape(model, text.split(' ')[1]), values = Object.fromEntries(box.ask.map(row => [row.key, row.value])); return [box.title, values, writeSketch(box.finish(model, { ...values, ...answers }))[0]]; };
test('the formulas come back as typed and the statement takes the change', () => {
  const [title, values, text] = change('equation e 0 6.28 48 "(20*cos(t))*0.001" "(10*sin(t))*0.001"', { x: '30*cos(t)' });
  assert.equal(title, 'Equation curve (mm)'); assert.equal(values.x, '20*cos(t)'); assert.equal(values.y, '10*sin(t)');
  assert.equal(text, 'equation e 0 6.28 48 "(30*cos(t))*0.001" "(10*sin(t))*0.001"');
});
test('a curve y(x), one in degrees and one with a fit tolerance keep their own form', () => {
  assert.equal(change('equation e -20 20 30 "x**2/40" unit mm', { y: 'x**2/80', t1: '30' })[2], 'equation e -20 30 30 "x**2/80" unit mm');
  assert.equal(change('equation e 0 90 48 "0.01*cos(t)" "0.01*sin(t)" unit deg', { x: '0.02*cos(t)' })[2], 'equation e 0 90 48 "0.02*cos(t)" "0.01*sin(t)" unit deg');
  assert.equal(change('equation e 0 1 10 "t" "t*t" tol 0.00001', { n: '20' })[2], 'equation e 0 1 20 "t" "t*t" tol 0.00001');
});
test('the menu offers it; bad answers are said', () => {
  const model = readSketch(['equation e 0 1 10 "t" "t*t"']);
  assert.equal(shapeEdit(model, 'e'), 'Edit equation');
  assert.match(editShape(model, 'e').finish(model, { x: 't', y: 't', t0: 'a', t1: '1', n: '4' }).error, /numbers/);
  assert.match(editShape(model, 'e').finish(model, { x: 't', y: '', t0: '0', t1: '1', n: '4' }).error, /formula/);
});
test('only the two ends of the curve are points', () => {
  const points = ['e.q0', 'e.q1', 'e.q2', 'r.q1', 'a'].map(name => ({ name }));
  const at = { u: 0, v: 0 };      // a curve that starts in the origin: the next line joins the curve, or the outline stays open
  assert.equal(nearestPointOf([{ name: 'O', ...at }, ...alongEquations(readSketch(['equation e 0 1 2 "t" "t*t"']), [{ name: 'e.q0', ...at }])], 1, 1, ([u, v]) => [u, v]).name, 'e.q0');
  assert.deepEqual(alongEquations(readSketch(['equation e 0 1 2 "t" "t*t"']), points).map(p => p.name), ['e.q0', 'e.q2', 'r.q1', 'a']);
});
