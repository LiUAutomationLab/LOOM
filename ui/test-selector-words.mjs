import assert from 'node:assert/strict';
import test from 'node:test';
import { edgeWordMeaning, pickOnlyFor, pickPromptFor, previewOutcome, selectorWords, toggleWord, wordsIn } from './src/moduleCommands.js';

test('classes with a selector offer their words, others do not', () => {
  assert.ok(selectorWords('Geometry.Operations.FilletEdges', 'selector').includes('parallel-z'));
  assert.ok(selectorWords('Geometry.Operations.DraftFaces', 'selector').includes('normal:+z'));
  assert.equal(selectorWords('Geometry.Operations.FilletEdges', 'radius'), null);
  assert.equal(selectorWords('Geometry.Solids.Box', 'selector'), null);
});
test('words are read from a quoted list', () => {
  assert.deepEqual(wordsIn(''), []);
  assert.deepEqual(wordsIn('"top, vertical"'), ['top', 'vertical']);
  assert.equal(wordsIn('other.selector'), null);
});
test('toggling adds and removes a word and writes a quoted list', () => {
  assert.equal(toggleWord('', 'top'), '"top"');
  assert.equal(toggleWord('"top"', 'vertical'), '"top, vertical"');
  assert.equal(toggleWord('"top, vertical"', 'top'), '"vertical"');
  assert.equal(toggleWord('"top"', 'top'), '');
  assert.equal(toggleWord('inputs.pick', 'top'), null);
});

test('an at list names edges for Fillet and Chamfer and faces for the face operations', () => {
  assert.equal(pickOnlyFor('Geometry.Operations.FilletEdges', 'at'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.ChamferEdges', 'at'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.PressPullFaces', 'at'), 'face');
  assert.equal(pickOnlyFor('Geometry.Operations.DraftFaces', 'at'), 'face');
  assert.equal(pickOnlyFor('Geometry.SheetMetal.EdgeFlange', 'at'), 'edge');   // sheet metal picks edges too
  assert.equal(pickOnlyFor('Geometry.SheetMetal.Hem', 'at'), 'edge');
  assert.equal(pickOnlyFor('Geometry.Operations.PressPullFaces', 'distance'), null);
  assert.equal(pickOnlyFor('Geometry.Solids.Box', 'at'), null);
});

test('edge words include the hole rims and the corner kinds, with what they take', () => {
  for (const word of ['holes', 'convex', 'concave']) assert.ok(selectorWords('Geometry.Operations.ChamferEdges', 'selector').includes(word));
  assert.match(edgeWordMeaning('holes'), /holes, bores and slot ends/);
  assert.match(edgeWordMeaning('circular'), /fillet arcs/);
  assert.equal(edgeWordMeaning('parallel-x'), '');
});

test('a failed live preview gives a message marked as the preview, a working one clears it', () => {
  assert.deepEqual(previewOutcome(null), { applied: false, error: null });
  const failed = previewOutcome({ previewError: 'A slot is a plain cut: choose kind simple for a slot' });
  assert.equal(failed.applied, false);
  assert.match(failed.error, /^Preview failed: A slot is a plain cut/);
  assert.deepEqual(previewOutcome({ source: 'x' }), { applied: true, error: '' });
});

test('a one-point face field says a click places it; a list says a click adds', () => {
  assert.equal(pickOnlyFor('Geometry.Hardware.HoleWizard', 'at'), 'face');
  assert.match(pickPromptFor('face', 'at', 'Point'), /Click a face in the 3D view to place it/);
  assert.doesNotMatch(pickPromptFor('face', 'at', 'Point'), /add|Remove last/);
  assert.match(pickPromptFor('face', 'at', 'List<Point>'), /to add them/);
  assert.match(pickPromptFor('edge', 'except', 'List<Point>'), /leave out/);
});
