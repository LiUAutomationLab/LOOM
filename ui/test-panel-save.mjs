// GAP-014 (2026-12-13): Ctrl+S with a feature panel open wrote the panel's preview to the file before OK.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { onSetAside, resumePanel, savedWithout, setPanelAside } from './src/panelSave.js';

globalThis.CustomEvent ||= class extends Event { constructor(name, init = {}) { super(name); this.detail = init.detail; } };

test('a save takes the preview of the panel on screen out of the text, and puts it back after', () => {
  const win = new EventTarget(), said = [];
  assert.equal(setPanelAside(win), null, 'no panel, nothing to wait for');
  const behind = onSetAside(() => null, () => {}, win);      // a panel in another tab, or with no preview in
  const front = onSetAside(() => { said.push('out'); return { name: 'Extrude', base: 'MT A { }' }; }, () => said.push('back'), win);
  assert.deepEqual(setPanelAside(win), { name: 'Extrude', base: 'MT A { }' });
  resumePanel(win);
  assert.deepEqual(said, ['out', 'back']);
  front(); behind();
  assert.equal(setPanelAside(win), null);
  assert.match(savedWithout('Extrude'), /^Saved without the open Extrude\./);
});

test('the save waits for the text without the preview and saves nothing else', () => {
  const read = name => readFileSync(new URL(`./src/${name}`, import.meta.url), 'utf8').replace(/\r\n/g, '\n');
  const workspace = read('LibraryWorkspace.jsx'), form = read('ModuleForm.jsx');
  assert.ok(workspace.indexOf('const aside = setPanelAside();') < workspace.indexOf('const saved = await saveRef.current?.();'));
  assert.match(workspace, /stateRef\.current\.source !== aside\.base\) \{ resumePanel\(\); setNotice\(`Not saved/);
  assert.match(form, /onRevert\?\.\(state\.group\);/);
  assert.match(form, /previewOn, previewAgain\]/);
});
