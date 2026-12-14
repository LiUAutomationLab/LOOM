import assert from 'node:assert/strict';
import test from 'node:test';
import { addFolder, deleteFolder, folderOf, freeFolderName, layoutFeatures, moveInto, pruneFolders, removeFrom, renameFolder, renameMember } from './src/browserFolders.js';

const box = name => ({ name, class: 'Geometry.Solids.Box' });
const hole = name => ({ name, class: 'Geometry.Operations.HoleSolid' });
const names = items => items.map(item => item.type === 'module' ? item.module.name : item.type === 'folder' ? `[${item.name}]` : `(${item.label})`);

test('a new folder takes the features out of their old folder and is named freely', () => {
  const one = addFolder([], 'Wing', ['a', 'b']);
  assert.deepEqual(one, [{ name: 'Wing', members: ['a', 'b'] }]);
  const two = addFolder(one, 'wing', ['b', 'c']);
  assert.deepEqual(two, [{ name: 'Wing', members: ['a'] }, { name: 'wing 2', members: ['b', 'c'] }]);
  assert.equal(freeFolderName(two, 'Wing'), 'Wing 3');
  assert.equal(freeFolderName([], '  a | "b"  '), 'a b');
  assert.equal(freeFolderName([], '   '), 'Folder');
});

test('moving into, out of, renaming and deleting a folder', () => {
  const folders = [{ name: 'A', members: ['x', 'y'] }, { name: 'B', members: ['z'] }];
  assert.deepEqual(moveInto(folders, 'B', ['x']), [{ name: 'A', members: ['y'] }, { name: 'B', members: ['z', 'x'] }]);
  assert.deepEqual(moveInto(folders, 'B', ['z']), folders, 'dropping on its own folder changes nothing');
  assert.deepEqual(moveInto(folders, 'Nope', ['x']), folders);
  assert.deepEqual(removeFrom(folders, ['z']), [{ name: 'A', members: ['x', 'y'] }], 'an emptied folder goes');
  assert.deepEqual(renameFolder(folders, 'A', 'B').map(folder => folder.name), ['B 2', 'B'], 'a taken name gets a number');
  assert.deepEqual(renameFolder(folders, 'A', 'A').map(folder => folder.name), ['A', 'B'], 'renaming to itself keeps it');
  assert.deepEqual(deleteFolder(folders, 'A'), [{ name: 'B', members: ['z'] }]);
  assert.equal(folderOf(folders, 'y'), 'A');
  assert.equal(folderOf(folders, 'q'), null);
});

test('a renamed feature stays in its folder; vanished features are pruned', () => {
  const folders = [{ name: 'A', members: ['x', 'y'] }, { name: 'B', members: ['gone'] }];
  assert.deepEqual(renameMember(folders, 'x', 'x2')[0].members, ['x2', 'y']);
  assert.deepEqual(pruneFolders(folders, ['x', 'y']), [{ name: 'A', members: ['x', 'y'] }]);
  assert.deepEqual(pruneFolders(undefined, ['x']), []);
});

test('a folder sits where its first member is, and the loose features keep the file order', () => {
  const modules = [box('a'), box('b'), box('c'), box('d'), box('e')];
  const items = layoutFeatures(modules, [{ name: 'Mid', members: ['d', 'b'] }]);
  assert.deepEqual(names(items), ['a', '[Mid]', 'c', 'e']);
  assert.deepEqual(items[1].modules.map(module => module.name), ['b', 'd'], 'in the file order inside');
});

test('a folder that has nothing showing is not drawn, and a feature is in one folder only', () => {
  const modules = [box('a'), box('b')];
  assert.deepEqual(names(layoutFeatures(modules, [{ name: 'Gone', members: ['zzz'] }])), ['a', 'b']);
  const items = layoutFeatures(modules, [{ name: 'One', members: ['a'] }, { name: 'Two', members: ['a', 'b'] }]);
  assert.deepEqual(names(items), ['[One]', '[Two]']);
  assert.deepEqual(items[1].modules.map(module => module.name), ['b']);
});

test('alike holes still fold inside a folder and outside it', () => {
  const modules = [box('base'), ...Array.from({ length: 3 }, (_, i) => hole(`pin${i}`)), hole('lone')];
  const items = layoutFeatures(modules, [{ name: 'Pins', members: ['pin0', 'pin1', 'pin2'] }]);
  assert.deepEqual(names(items), ['base', '[Pins]', 'lone']);
  assert.deepEqual(names(items[1].items), ['(pin)']);
  assert.deepEqual(names(layoutFeatures(modules, [], { grouped: false })), ['base', 'pin0', 'pin1', 'pin2', 'lone']);
});
