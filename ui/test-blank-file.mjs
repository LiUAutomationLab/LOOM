// The blank file of New, the plus button and a Chat build (blankFile.js, chat/liveHandoff.js). The server's side: tests/test_blank_files.py.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { isBlankFile, openBlankFile, savedNow, shownName, tellUnsaved } from './src/blankFile.js';
import { buildInBlank, fileWhenBuilt, takeHandoff } from './src/chat/liveHandoff.js';

const FIRST = 'User Library/Untitled/Untitled.mt', SECOND = 'User Library/Untitled2/Untitled2.mt';
const heard = (target, name) => { const rows = []; target.addEventListener(name, event => rows.push(event.detail)); return rows; };

test('only the names git leaves out are blank files, and they are shown with a space', () => {
  for (const path of [FIRST, SECOND, 'User Library/Untitled10/Untitled10.mt']) assert.ok(isBlankFile(path), path);
  for (const path of ['', undefined, 'User Library/Bike/Untitled.mt', 'User Library/UntitledChair/UntitledChair.mt', 'User Library/Untitled/Untitled2.mt', 'User Library/Untitled/Documents/Sheet.mt']) assert.ok(!isBlankFile(path), path);
  assert.deepEqual([FIRST, SECOND, 'User Library/Bike/Hub2.mt'].map(shownName), ['Untitled', 'Untitled 2', 'Hub2']);
});

test('the server is told what this window has not saved; only a new file is added to the library list', async () => {
  const target = new EventTarget(), changed = heard(target, 'mt-library-changed'), asked = [];
  tellUnsaved(() => [FIRST]);
  const api = reused => async (route, options) => { asked.push([route, JSON.parse(options.body)]); return { source_path: SECOND, reused, library_entry: { project: 'Untitled2' }, library_folders: [] }; };
  await openBlankFile(api(false), { project: 'Bike', holds: [FIRST, 'x.mt'] }, target);
  assert.equal(asked[0][0], '/api/library/blank');
  assert.deepEqual([asked[0][1].project, asked[0][1].unsaved], ['Bike', [FIRST, 'x.mt']]);
  assert.equal(changed[0].added.draft, true);
  await openBlankFile(api(true), {}, target);
  assert.equal(changed.length, 1);
  tellUnsaved(() => []);
});

test('a Chat build starts in the blank draft, and the file is filed under what the agent said', async () => {
  const target = new EventTarget(), opened = heard(target, 'mt-open-model'), filed = heard(target, 'mt-blank-file'), told = heard(target, 'mt-chat-handoff');
  const path = await buildInBlank(async () => ({ source_path: FIRST, reused: true }), { task: 'a wall hook', called: 'wall hook' }, { project: 'Bike', holds: ['User Library/Bike/Bike.mt'] }, target);
  assert.equal(path, FIRST);
  assert.deepEqual([opened[0].path, opened[0].created, told.length], [FIRST, true, 1]);
  assert.equal(takeHandoff(FIRST).task, 'a wall hook');
  assert.ok(fileWhenBuilt({ path: FIRST, called: 'wall hook' }, { filed: { kind: 'part', name: '' } }, target));
  assert.ok(fileWhenBuilt({ path: FIRST }, { filed: { kind: 'assembly', name: 'Trolley' } }, target));
  assert.deepEqual(filed.map(row => [row.kind, row.name]), [['part', 'WallHook'], ['assembly', 'Trolley']]);
  assert.ok(!fileWhenBuilt({ path: FIRST }, { filed: null }, target), 'nothing said: it stays a draft');
  assert.ok(!fileWhenBuilt({ path: 'User Library/Bike/Hub.mt' }, { filed: { kind: 'part', name: 'X' } }, target));
});

test('a draft is saved before it is filed, and a save that does not come is an error', async () => {
  const target = new EventTarget();
  target.addEventListener('mt-save', () => target.dispatchEvent(new CustomEvent('mt-file-saved', { detail: { path: FIRST } })), { once: true });
  await savedNow(FIRST, target, 50);
  await assert.rejects(savedNow(SECOND, target, 20), /Untitled 2 could not be saved/);
});

test('New, the plus button and Home open the blank file, not the dialog', () => {
  const app = readFileSync('src/App.jsx', 'utf8');
  assert.match(app, /<DocumentTabs [^\n]*onNew=\{newBlank\}/);
  assert.match(app, /onNewFile=\{newBlank\} onNewProject/);
  assert.match(app, /id: 'new-file'[^\n]*run: newBlank/);
  assert.match(app, /newBlank\(\); \}\}><FilePlus2/);
});
