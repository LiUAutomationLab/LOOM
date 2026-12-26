// Deleting in the Library (libraryTrash.js): the question, the notice, and which open files go along. Run: node --test test-library-trash.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { deletedWords, deleteQuestion, isProject, pathsIn, renamedIn } from './src/libraryTrash.js';

test('a deletion takes along the file itself or what is in the folder, not a neighbour with a longer name', () => {
  const open = ['User Library/A/A.mt', 'User Library/A/library/P.mt', 'User Library/AB/AB.mt', 'User Library/A/A.mt'];
  assert.deepEqual(pathsIn(['User Library/A'], open), ['User Library/A/A.mt', 'User Library/A/library/P.mt']);
  assert.deepEqual(pathsIn(['User Library/AB/AB.mt'], open), ['User Library/AB/AB.mt']);
});

test('only a folder right under User Library is a project', () => {
  assert.equal(isProject('User Library/A'), true);
  for (const path of ['User Library', 'User Library/A/library', 'Standard Library/A', '', undefined]) assert.equal(isProject(path), false);
});

test('the question names what goes, and says what is lost', () => {
  const one = deleteQuestion({ names: ['A'] });
  assert.equal(one.title, 'Delete A?');
  assert.match(one.message, /^It goes to the Trash/);
  const many = deleteQuestion({ names: Array.from({ length: 10 }, (_, at) => `D${at}`), drafts: true, unsaved: ['D3'] });
  assert.equal(many.title, 'Delete 10 drafts?');
  assert.match(many.message, /D7 \+2\. They go to the Trash.*Unsaved changes in D3 will be lost\.$/);
});

test('the notice counts drafts as drafts, and a mix as projects', () => {
  assert.equal(deletedWords([{ kind: 'file', path: 'User Library/A/P.mt' }]), 'Deleted P.');
  assert.equal(deletedWords([{ kind: 'draft', path: 'a' }, { kind: 'draft', path: 'b' }]), 'Deleted 2 drafts.');
  assert.equal(deletedWords([{ kind: 'draft', path: 'a' }, { kind: 'project', path: 'b' }]), 'Deleted 2 projects.');
});

test('a pin follows the new name and keeps its place', () => {
  assert.deepEqual(renamedIn(['X', 'A', 'Y'], 'A', 'B'), ['X', 'B', 'Y']);
  assert.deepEqual(renamedIn(['X'], 'A', 'B'), ['X']);
});
