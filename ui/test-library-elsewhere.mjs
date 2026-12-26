// What a folder holds that the Models list leaves out, counted with its subfolders. Run: node --test test-library-elsewhere.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { countElsewhere } from './src/libraryFiles.js';

test('a folder counts its own hidden files and those of its subfolders', () => {
  const counts = countElsewhere({ 'User Library/A/Documents': { documents: 2, other: 1 }, 'User Library/A/Documents/Drawings': { documents: 3, other: 0 } });
  assert.equal(counts['User Library/A/Documents'], 6);
  assert.equal(counts['User Library/A/Documents/Drawings'], 3);
  assert.equal(counts['User Library/B'], undefined);
  assert.deepEqual(countElsewhere(), {});
});
