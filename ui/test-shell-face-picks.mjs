// F-h item: Shell takes the faces to remove by picking them (the `at` field), like the other feature panels.
import test from 'node:test';
import assert from 'node:assert/strict';
import { pickKeepsDirection, pickLabelFor, pickOnlyFor, pickSnapFor } from './src/moduleCommands.js';

const SHELL = 'Geometry.Operations.ShellSolid';

test('Shell: a click lands on a face, keeps its direction and the row says what the faces are for', () => {
  assert.equal(pickOnlyFor(SHELL, 'at'), 'face');
  assert.equal(pickKeepsDirection(SHELL, 'at'), true);
  assert.equal(pickSnapFor(SHELL, 'at'), null);
  assert.equal(pickLabelFor(SHELL, 'at'), 'Faces to remove');
});

test('Shell: the per-face thickness points are not picks of the removed faces, other classes keep their label', () => {
  assert.equal(pickOnlyFor(SHELL, 'thicknessAt'), null);
  assert.equal(pickLabelFor('Geometry.Operations.FilletFullRound', 'at'), 'Faces');
  assert.equal(pickLabelFor('Geometry.Operations.FilletEdges', 'at'), 'Edges');
});
