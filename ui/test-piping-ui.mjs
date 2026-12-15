import test from 'node:test';
import assert from 'node:assert/strict';
import { filterSpools, spoolsOf } from './src/spools.js';
import { matchesQuery } from './src/browserFilter.js';
import { lineListSummary, shownRows } from './src/lineList.js';

const wire = { meshes: [{ id: 'c', spool: 'A-S10', spool_piece: 'Pipe 60.3 x 2.9 mm' }, { id: 'a', spool: 'A-S2', spool_piece: 'Elbow 90' }, { id: 'b', spool: 'A-S2', spool_piece: 'Flange DN50' }, { id: 'g', label: 'gasket' }] };

test('the spools of the model in the order of their numbers, what is fitted on site left out', () => {
  assert.deepEqual(spoolsOf(wire).map(row => [row.spool, row.pieces.map(piece => piece.id)]), [['A-S2', ['a', 'b']], ['A-S10', ['c']]]);
  assert.deepEqual(spoolsOf(null), []);
  assert.deepEqual(filterSpools(spoolsOf(wire), 'flange', matchesQuery).map(row => row.pieces.map(piece => piece.id)), [['b']]);
  assert.equal(filterSpools(spoolsOf(wire), 's2', matchesQuery)[0].pieces.length, 2);
});

test('the line list check says what is kept and what differs', () => {
  const found = { kept: 'Skid.lines.csv', lines: 2, rows: [['A', 'all', 'ok', '', '', 'as in the list'], ['B', 'line', 'missing', 'B', '', 'the line is not in the model']] };
  assert.equal(lineListSummary(found), '2 lines in Skid.lines.csv. 1 difference with the model.');
  assert.deepEqual(shownRows(found).map(row => [row.what, row.result]), [['', 'As in the list'], ['line', 'The line is not in the model']]);
  assert.equal(lineListSummary({ kept: null }), 'No line list is kept with this model yet.');
});

test('the line list check is found by the search', async () => {
  const { ribbonActions } = await import('./src/commandMap.js');
  assert.ok(ribbonActions().some(row => row.action === 'pipes:lines'));
});

test('the New drawing button asks for a plain drawing: a click is not a kind of drawing', async () => {
  const { readFileSync } = await import('node:fs');
  const text = readFileSync(new URL('./src/drawing/DrawingWorkspace.jsx', import.meta.url), 'utf8');
  assert.ok(!/onClick=\{create\}/.test(text));
});

test('the top buttons get narrower in a narrow window, so the one that hides the side panel stays in it (HS-011)', async () => {
  const { readFileSync } = await import('node:fs');
  assert.match(readFileSync(new URL('./src/viewBars.css', import.meta.url), 'utf8'), /max-width: 860px\)[\s\S]*?\.topbar \.icon-button\.icon-button \{ width: 26px !important/);
});
