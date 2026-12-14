// Audit AS-025 (2026-12-08): Edit in context. A component's right-click starts it; the other parts fade in the 3D view (contextFade.js); the
// panel (EditInContext.jsx) writes an input's binding from a pick on another part (server: mtstudio/studio/edit_in_context.py).
// Run: node test-edit-in-context.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { applyFade, FADED_OPACITY, fadeMesh } from './src/contextFade.js';

const mesh = () => ({ material: { transparent: false, opacity: 1, depthWrite: true }, userData: {} });

test('every part but the edited one fades, and comes back as it was', () => {
  const meshes = new Map([['cola', mesh()], ['glass', mesh()], ['crown', mesh()]]);
  meshes.get('crown').material.opacity = 0.9;   // a part that was already a little see-through keeps that afterwards
  assert.equal(applyFade(meshes, ['cola']), 2);
  assert.equal(meshes.get('cola').material.opacity, 1);
  assert.equal(meshes.get('glass').material.opacity, FADED_OPACITY);
  assert.equal(meshes.get('glass').material.depthWrite, false);
  assert.equal(applyFade(meshes, ['cola']), 0);   // put on again (after a rebuild): only new meshes change
  assert.equal(applyFade(meshes, null), 2);
  const { transparent, opacity, depthWrite } = meshes.get('crown').material;
  assert.deepEqual({ transparent, opacity, depthWrite }, { transparent: false, opacity: 0.9, depthWrite: true });
  assert.equal(fadeMesh({ material: [], userData: {} }, true), false);   // a mesh of several materials is left alone
});

test('the Browser offers Edit in context on every component, and the app shows one panel', () => {
  const tree = readFileSync(new URL('./src/BrowserTree.jsx', import.meta.url), 'utf8');
  assert.match(tree, /assembly\?\.components\.some\(row => row\.module\.name === menu\.module\.name\) && <button role="menuitem"[^>]*onClick=\{\(\) => \{ startEditInContext\(menu\.module\.name\)/);
  const app = readFileSync(new URL('./src/App.jsx', import.meta.url), 'utf8');
  assert.match(app, /\{moduleTools && <EditInContext tools=\{moduleTools\} \/>\}/);
  const view = readFileSync(new URL('./src/ThreeWireframe.jsx', import.meta.url), 'utf8');
  assert.match(view, /attachContextFade\(\{meshes:\(\)=>nativeMeshes,wake\}\)/);
});

test('the panel reads the inputs, picks on another part and writes the binding (or breaks it)', () => {
  const panel = readFileSync(new URL('./src/EditInContext.jsx', import.meta.url), 'utf8');
  assert.match(panel, /tools\.run\('context\.inputs', \{ name \}\)/);
  assert.match(panel, /tools\.run\('context\.pick', \{ name, input: picking, mesh: detail\.objectId/);
  assert.match(panel, /tools\.run\('module\.edit', \{ name, bindings: \{ \[input\]: text \} \}\)/);
  assert.match(panel, /fire\('mt-context-fade', \{ keep: found\.keep \}\)/);
  assert.match(panel, /onClick=\{\(\) => write\(row\.name, null\)\}>.*Break/);
});
