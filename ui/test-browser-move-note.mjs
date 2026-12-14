import assert from 'node:assert/strict';
import test from 'node:test';
import { moveFailure } from './src/browserMoveNote.js';

test('a refused move gives the server reason as it is', () => {
  const reason = "Cannot move 'base' there: 'cut1' reads 'base', so 'cut1' must stay after it.";
  assert.deepEqual(moveFailure(new Error(reason)), { ignore: false, text: reason });
  assert.equal(moveFailure('Error: nope').text, 'nope');
  assert.equal(moveFailure(undefined).text, 'Not moved.');
});

test('a move to where the feature already is is not an error when the drop changes a folder', () => {
  assert.equal(moveFailure(new Error("'cut1' is already before 'hole1'.")).ignore, true);
  assert.equal(moveFailure(new Error("'cut1' is already there.")).ignore, true);
  assert.equal(moveFailure(new Error("'cut1' is part of the same statement as 'x'.")).ignore, false);
});
