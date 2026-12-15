import test from 'node:test';
import assert from 'node:assert/strict';
import { closeQuestion, forgetOpenWork, noteOpenWork, openWorkNames, parkSketch3D, parkedSketch3D, withOpenWork } from './src/openWork.js';

const path = 'User Library/A/A.mt', other = 'User Library/B/B.mt';

test('an open sketch with changes counts as unsaved work of its own file, and is named when the tab is closed', () => {
  assert.deepEqual(openWorkNames(path), []);
  noteOpenWork(path, '2d', 'The sketch Sketch1'); noteOpenWork(path, '3d', 'The new 3D sketch');
  assert.deepEqual(openWorkNames(path), ['The sketch Sketch1', 'The new 3D sketch']);
  assert.deepEqual(openWorkNames(other), []);
  assert.match(closeQuestion('A', openWorkNames(path)).message, /^The sketch Sketch1 and the new 3D sketch are open and not finished/);
  noteOpenWork(path, '3d', '');
  assert.match(closeQuestion('A', openWorkNames(path)).message, /^The sketch Sketch1 is open and not finished/);
  noteOpenWork(path, '2d', '');      // finished, saved, or undone to how it was
  assert.deepEqual(openWorkNames(path), []);
});

test('the tabs marked as unsaved: the text that is, and the open sketches', () => {
  const unsaved = { [other]: true, [path]: false };
  assert.equal(withOpenWork(unsaved, {}), unsaved);
  assert.deepEqual(withOpenWork(unsaved, { [path]: { '2d': 'Sketch1' } }), { [other]: true, [path]: true });
});

test('a 3D sketch off the screen is kept for its own file, and goes with the closed tab', () => {
  const held = { session: { history: [1] }, target: { name: 'path1' } };
  parkSketch3D(path, held); noteOpenWork(path, '3d', 'path1');
  assert.equal(parkedSketch3D(path), held); assert.equal(parkedSketch3D(other), null);
  forgetOpenWork(path);
  assert.equal(parkedSketch3D(path), null); assert.deepEqual(openWorkNames(path), []);
});
