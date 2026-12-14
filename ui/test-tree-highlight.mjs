// The Browser lights a feature's body in the 3D view (2026-11-22): its own body, else the bodies it went on into.
import assert from 'node:assert/strict';
import test from 'node:test';
import { idsOfModules } from './src/sceneContext.js';

const rows = [{ id: 'col' }, { id: 'g0' }, { id: 'g1' }];
const keys = new Map([['col', ['body:algorithm.capped']], ['g0', ['body:algorithm.gussetX']], ['g1', ['body:algorithm.gussetY']]]);
const info = { col: { callChain: [{ instance_path: 'make_output.capped' }, { instance_path: 'make_output.shoe' }, { instance_path: 'make_output.post' }] } };

test('a feature lights the body it made', () => {
  assert.deepEqual([...idsOfModules(['gussetX'], rows, keys, info)], ['g0']);
  assert.deepEqual([...idsOfModules(['gussetX', 'gussetY'], rows, keys, info)], ['g0', 'g1']);
});

test('a feature whose body went on into another lights that one', () => {
  assert.deepEqual([...idsOfModules(['post'], rows, keys, info)], ['col']);
});

test('nothing named, or a feature with no body, lights nothing', () => {
  assert.equal(idsOfModules([], rows, keys, info).size, 0);
  assert.equal(idsOfModules(['axisLine'], rows, keys, info).size, 0);
});

test('a feature with no body of its own lights the body its output went into, through the model', () => {
  const modules = [{ name: 'axis', bindings: {} }, { name: 'post', bindings: { paths: '[axis.line]' } }, { name: 'shoe', bindings: { solid: 'post.solid' } },
    { name: 'capped', bindings: { solid: 'shoe.solid' } }, { name: 'gussetX', bindings: { corner: 'gxCorner.point' } }, { name: 'postal', bindings: { solid: 'xpost.solid' } }];
  const noChain = {};
  assert.deepEqual([...idsOfModules(['post'], rows, keys, noChain, '', modules)], ['col'], 'post -> shoe -> capped: the column');
  assert.deepEqual([...idsOfModules(['axis'], rows, keys, noChain, '', modules)], ['col']);
  assert.equal(idsOfModules(['gxCorner'], rows, keys, noChain, '', modules).size, 1, 'a point used by a gusset lights the gusset');
  assert.equal(idsOfModules(['xpost'], rows, keys, noChain, '', [{ name: 'shoe', bindings: { solid: 'post.solid' } }]).size, 0, 'names are whole words');
});

test('Esc in the 3D view tells the Browser to clear its rows, and the viewer clears its own selection and focus', async () => {
  const { readFileSync } = await import('node:fs');
  const viewer = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  assert.match(viewer, /dispatchEvent\(new CustomEvent\('mt-clear-selection'\)\)/, 'the viewer sends the clear');
  assert.match(viewer, /\.modal-backdrop, \.sketch-editor, \.module-form/, 'but not while a dialog, the sketch editor or a feature panel has Esc');
  assert.match(tree, /addEventListener\('mt-clear-selection'/, 'the Browser listens for it');
});
