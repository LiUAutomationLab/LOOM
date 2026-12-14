import assert from 'node:assert/strict';
import test from 'node:test';
import { hintFor, showHint } from './src/hints.js';

test('each blocked case has a plain next step', () => {
  assert.match(hintFor('noModel'), /Open a model first/);
  assert.match(hintFor('needs3d'), /3D/);
  assert.match(hintFor('noSelection', 'delete'), /press Delete/);
  assert.match(hintFor('noSelection', 'rename'), /press F2/);
  assert.equal(hintFor('unknown'), '');
});

test('showHint raises a notice event with the text, and is harmless outside a browser', () => {
  assert.doesNotThrow(() => showHint('noModel'));
  const sent = [];
  globalThis.window = { dispatchEvent: event => sent.push(event.detail.text) };
  globalThis.CustomEvent = class { constructor(name, init) { this.name = name; this.detail = init.detail; } };
  showHint('needs3d'); showHint('unknown');
  assert.deepEqual(sent, [hintFor('needs3d')]);
  delete globalThis.window; delete globalThis.CustomEvent;
});

import { filterCommands, visibleId } from './src/commandSearch.js';
test('a command is found by its id, and only real ids are shown', () => {
  const commands = [{ id: 'parameters', label: 'Sweep and configurations' }, { id: 'open:A/B.mt', label: 'Open B' }, { id: 'raw', label: 'Run x' }];
  assert.deepEqual(filterCommands(commands, 'parameters').map(c => c.id), ['parameters']);
  assert.deepEqual(commands.map(visibleId), ['parameters', '', '']);
});
