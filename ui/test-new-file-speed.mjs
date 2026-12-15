// File > New MT file opens without reading the whole library again: the new row is added to the list the window has (libraryAdd.js), the class
// lists are asked again later (libraryLists.js), and the Sketch tab is a request the new ribbon takes when it mounts (workspaceRequest.js).
import test from 'node:test';
import assert from 'node:assert/strict';
import { withAddedFile } from './src/libraryAdd.js';
import { AFTER_NEW_FILE_MS, createLibraryLists } from './src/libraryLists.js';
import { chooseWorkspace, takeWorkspaceRequest } from './src/workspaceRequest.js';

const row = path => ({ source_path: path, name: path.split('/').pop().slice(0, -3), project: path.split('/')[1] });

test('a new file is added to the list in its place, with its project and folders', () => {
  const list = { entries: [row('Standard Library/A.mt'), row('User Library/Pen/Pen.mt')], projects: ['Pen'], folders: ['User Library/Pen'], modified: { Pen: 1 }, tags: {}, lazy: true };
  const next = withAddedFile(list, { entry: row('User Library/Cup/Cup.mt'), folders: ['User Library/Cup'], project: 'Cup' });
  assert.deepEqual(next.entries.map(item => item.source_path), ['Standard Library/A.mt', 'User Library/Cup/Cup.mt', 'User Library/Pen/Pen.mt']);
  assert.deepEqual(next.projects, ['Cup', 'Pen']);
  assert.equal(withAddedFile(list, { entry: row('User Library/Cup/Cup.mt'), project: 'Cup', draft: true }).tags.Cup, 'draft', 'a new draft is listed as one at once');
  assert.deepEqual(next.folders, ['User Library/Cup', 'User Library/Pen']);
  assert.ok(next.modified.Cup > 1);
  assert.equal(list.entries.length, 2, 'the list given is shared by its readers and stays as it was');
  assert.equal(withAddedFile(next, { entry: row('User Library/Cup/Cup.mt'), project: 'Cup' }).entries.length, 3, 'two listeners adding the same file add it once');
});

test('with no list yet, or nothing to add, the list is read again', () => {
  assert.equal(withAddedFile(null, { entry: row('User Library/Cup/Cup.mt') }), null);
  assert.equal(withAddedFile({ entries: [] }, null), null);
});

test('the class lists are asked again later after a new file, at once after any other change', async () => {
  const asked = [], target = new EventTarget(), lists = createLibraryLists(command => { asked.push(command); return Promise.resolve([]); }, target);
  lists.subscribe(() => {});
  assert.equal(asked.length, 2);
  const newFile = new Event('mt-library-changed'); newFile.detail = { added: { entry: row('User Library/Cup/Cup.mt') } };
  target.dispatchEvent(newFile);
  assert.equal(asked.length, 2, 'not while the new model opens');
  target.dispatchEvent(new Event('mt-library-changed'));
  assert.equal(asked.length, 4, 'any other change asks at once (and the waiting new-file reload is dropped)');
  await new Promise(resolve => setTimeout(resolve, AFTER_NEW_FILE_MS + 100));
  assert.equal(asked.length, 4);
});

test('the new ribbon takes the workspace request once; an old request is dropped', () => {
  const heard = [], target = new EventTarget();
  target.addEventListener('mt-choose-workspace', event => heard.push(event.detail));
  chooseWorkspace({ space: 'design', tab: 'sketch' }, target);
  assert.deepEqual(heard, [{ space: 'design', tab: 'sketch' }], 'ribbons already there hear it now');
  assert.deepEqual(takeWorkspaceRequest(), { space: 'design', tab: 'sketch' });
  assert.equal(takeWorkspaceRequest(), null, 'only the first ribbon to mount takes it');
  chooseWorkspace({ space: 'design', tab: 'sketch' }, target);
  assert.equal(takeWorkspaceRequest(Date.now() + 60000), null);
});
