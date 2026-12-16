import assert from 'node:assert/strict';
import test from 'node:test';
import { signatureOf, leanHistory } from './src/modelSignature.js';
import { instanceRow } from './src/workspaceTransport.js';

const mesh = (id, at = 0) => ({ id, vertices: Array.from({ length: 30 }, (_, i) => [i + at, i / 3, -i]), triangles: Array.from({ length: 20 }, (_, i) => [i, i + 1, i + 2]), provenance: { output_port: 'solid' } });
const model = (...meshes) => ({ geometry: { wireframe: { meshes } }, recipe: { parameters: [{ id: 'w', default_value: 1 }] } });

test('the same content has the same short name, a copy too', () => {
  const one = model(mesh('a'), mesh('b', 2));
  assert.equal(signatureOf(one), signatureOf(structuredClone(one)));
  assert.equal(signatureOf(one).length, 16);
  assert.equal(signatureOf({ a: 1, b: undefined }), signatureOf({ a: 1 }), 'as in JSON, a key without a value is no key');
});

test('any change gives another name', () => {
  const base = signatureOf(model(mesh('a'), mesh('b')));
  const moved = model(mesh('a'), mesh('b')); moved.geometry.wireframe.meshes[1].vertices[29][2] += 1e-9;
  const turned = model(mesh('a'), mesh('b')); turned.geometry.wireframe.meshes[0].triangles[3].reverse();
  const wider = model(mesh('a'), mesh('b')); wider.recipe.parameters[0].default_value = 2;
  const names = [base, signatureOf(moved), signatureOf(turned), signatureOf(wider), signatureOf(model(mesh('b'), mesh('a'))), signatureOf(model(mesh('a'))), signatureOf({ ...model(mesh('a'), mesh('b')), node_positions: { a: 1 } })];
  assert.equal(new Set(names).size, names.length);
  assert.notEqual(signatureOf([[1, 2], [3]]), signatureOf([[1], [2, 3]]));
  assert.notEqual(signatureOf(['1']), signatureOf([1]));
  assert.notEqual(signatureOf({ ab: 'c' }), signatureOf({ a: 'bc' }));
});

test('a placed copy is named without making its own list of vertices', () => {
  const local = mesh('a').vertices, placed = x => instanceRow({ id: 'p', vertices: local, triangles: [], instance: { mesh: 'a', m: [1, 0, 0, x, 0, 1, 0, 0, 0, 0, 1, 0] } });
  const row = placed(5);
  let read = 0; const get = Object.getOwnPropertyDescriptor(row, 'vertices').get;
  Object.defineProperty(row, 'vertices', { enumerable: true, configurable: true, get() { read += 1; return get.call(this); } });
  assert.equal(signatureOf(model(row)), signatureOf(model(placed(5))));
  assert.notEqual(signatureOf(model(row)), signatureOf(model(placed(6))));
  assert.equal(read, 0);
});

test('undo steps keep their text, and the shapes only near where you are', () => {
  const steps = [0, 1, 2, 3].map(i => ({ source: `MT ${i}`, group: null, geometry: { wireframe: { meshes: [mesh('a', i)] } }, recipe: {} }));
  assert.equal(leanHistory(steps, 3, 1000), steps, 'small models are kept whole');
  const lean = leanHistory(steps, 3, 120);
  assert.deepEqual(lean.map(step => Boolean(step.geometry)), [false, false, true, true]);
  assert.deepEqual(lean.map(step => step.source), ['MT 0', 'MT 1', 'MT 2', 'MT 3']);
  assert.ok(leanHistory(steps, 3, 1)[3].geometry, 'the step you are at always keeps them');
  const untold = steps.map((step, i) => i ? step : { ...step, source: '' });
  assert.ok(leanHistory(untold, 3, 1)[0].geometry, 'a step with no text can only be shown from its shapes');
  const shared = mesh('a'), same = steps.map(step => ({ ...step, geometry: { wireframe: { meshes: [shared] } } }));
  assert.equal(leanHistory(same, 3, 60), same, 'a list that steps share counts once');
});
