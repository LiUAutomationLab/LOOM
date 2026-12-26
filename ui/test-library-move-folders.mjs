// The folders of its project a file can be moved to.
import test from 'node:test';
import assert from 'node:assert/strict';
import { foldersFor, holdsModels } from './src/projectFolders.js';

test('a file can go to the top, to the folders for models, and to the new ones', () => {
  assert.deepEqual(foldersFor('User Library/Pen/Cap.mt', ['Documents', 'Documents/Drawings', 'harness', 'Parts', 'Parts/Made']), ['Assemblies', 'Parts', 'Parts/Bought', 'Parts/Fasteners', 'Parts/Made']);
  assert.deepEqual(foldersFor('User Library/Pen/library/Cap.mt', ['library', 'Arms']), ['', 'Arms']);      // a project with library keeps it
  assert.equal(holdsModels('Documents/Drawings'), false);
  assert.equal(holdsModels(''), true);
});
