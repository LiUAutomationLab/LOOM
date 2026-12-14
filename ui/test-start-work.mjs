import test from 'node:test';
import assert from 'node:assert/strict';
import { projectOf, workRows } from './src/startWork.js';

test('unsaved work comes first, newest edit first, and is not listed twice', () => {
  const recent = [
    { path: 'User Library/Table/SimpleTable.mt', openedAt: 50 },
    { path: 'User Library/Robotics/UR10e.mt', openedAt: 90 },
    { path: 'User Library/CokeBottle/CokeBottle.mt', openedAt: 70 },
  ];
  const drafts = [
    { path: 'User Library/CokeBottle/CokeBottle.mt', savedAt: 10, characters: 5 },
    { path: 'User Library/Hej/testing.mt', savedAt: 20, characters: 7 },     // a draft of a model not in Recent still shows
  ];
  const rows = workRows(recent, drafts);
  assert.deepEqual(rows.map(row => row.path), [
    'User Library/Hej/testing.mt', 'User Library/CokeBottle/CokeBottle.mt',
    'User Library/Robotics/UR10e.mt', 'User Library/Table/SimpleTable.mt',
  ]);
  assert.equal(rows[0].draft.characters, 7);
  assert.equal(rows[2].draft, undefined);
  assert.equal(rows[2].at, 90);
});

test('the project is shown only when it differs from the file name', () => {
  assert.equal(projectOf('User Library/Robotics/UR10e.mt'), 'Robotics');
  assert.equal(projectOf('User Library/IPhone18Pro/IPhone18Pro.mt'), '');
  assert.equal(projectOf('User Library/Hej/testing.mt'), 'Hej');
  assert.equal(projectOf('Loose.mt'), '');
});
