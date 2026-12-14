import assert from 'node:assert/strict';
import test from 'node:test';
import { highlightPieces, sectionRows } from './src/commandSearch.js';

test('the words of the query are marked in the label, in any case, once', () => {
  assert.deepEqual(highlightPieces('Show Node modeller', 'node mod'), [{ text: 'Show ', hit: false }, { text: 'Node', hit: true }, { text: ' ', hit: false }, { text: 'mod', hit: true }, { text: 'eller', hit: false }]);
  assert.deepEqual(highlightPieces('Fit view', ''), [{ text: 'Fit view', hit: false }]);
  assert.deepEqual(highlightPieces('Fit view', 'zzz'), [{ text: 'Fit view', hit: false }]);
  assert.deepEqual(highlightPieces('Import STEP', 'IMPORT step'), [{ text: 'Import', hit: true }, { text: ' ', hit: false }, { text: 'STEP', hit: true }]);
  assert.deepEqual(highlightPieces('aaa', 'aa a'), [{ text: 'aaa', hit: true }]);       // overlapping matches are one piece
  assert.deepEqual(highlightPieces('', 'x'), [{ text: '', hit: false }]);
});

test('with nothing typed: recent first, then each group under its name', () => {
  const list = [{ id: 'a', group: 'File' }, { id: 'b', group: 'View' }, { id: 'c', group: 'File', recent: true }, { id: 'd' }, { id: 'e', group: 'View' }];
  const { rows, order } = sectionRows(list);
  assert.deepEqual(rows.map(row => row.head || row.command.id), ['Recent', 'c', 'File', 'a', 'View', 'b', 'e', 'Other', 'd']);
  assert.deepEqual(order.map(command => command.id), ['c', 'a', 'b', 'e', 'd']);
  assert.deepEqual(sectionRows([]), { rows: [], order: [] });
});

test('commands that share a label root show their kind as a second line; a lone command shows none', async () => {
  const { addKindNotes } = await import('./src/commandSearch.js');
  const { kindsByClass } = await import('./src/commandMap.js');
  const kinds = kindsByClass();
  assert.equal(kinds.get('Geometry.Operations.MirrorSolid'), 'Whole body');
  const commands = [{ id: 'a', cls: 'Geometry.Operations.MirrorSolid', label: 'Insert MirrorSolid' }, { id: 'b', cls: 'Geometry.Operations.MirrorFeature', label: 'Insert Mirror feature' }, { id: 'c', cls: 'Geometry.Operations.MirrorFeatures', label: 'Insert Mirror features' },
    { id: 'd', cls: 'Geometry.Operations.RotateSolid', label: 'Insert Rotate' }, { id: 'e', label: 'Change theme' }];
  const noted = addKindNotes(commands, kinds);
  assert.deepEqual(noted.map(command => command.detail), ['Whole body', 'A feature', 'Several features', undefined, undefined]);
  assert.equal(addKindNotes(commands.slice(0, 1), kinds)[0].detail, undefined, 'one command of its root needs no note');
  assert.equal(commands[0].detail, undefined, 'the input is not changed');
});
