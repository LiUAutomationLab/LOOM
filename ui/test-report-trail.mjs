// What a bug report remembers of the last minutes (help/recorder.js): the pick, the menu command and the file that opened (report 20261213-b7e1ffe6 had none of them)
import assert from 'node:assert/strict';
import test from 'node:test';

const heard = new Map();
globalThis.window = { addEventListener: (name, listener) => heard.set(name, listener), setInterval: () => 0 };
globalThis.document = { querySelector: () => null, documentElement: { classList: { contains: () => false } } };
globalThis.localStorage = { getItem: () => null, setItem() {} };
const { currentPick, notePick, recentTrail, startRecorder } = await import('./src/help/recorder.js');

test('the pick, the menu command and the opened file are in the trail, in order', () => {
  startRecorder(() => Promise.resolve());
  notePick({ label: 'white 10', made: ['knightEyes (BooleanDifference)'] });
  notePick({ label: 'white 10', made: ['knightEyes (BooleanDifference)'] });   // drawn again, not picked again
  heard.get('click')({ target: { closest: () => ({ textContent: 'Open part in new tab' }) } });
  heard.get('click')({ target: { closest: () => null } });
  heard.get('mt-open-model')({ detail: { path: 'User Library/ChessSet/library/Felt.mt' } });
  assert.deepEqual(recentTrail().map(row => [row.kind, row.what]), [['pick', 'white 10'], ['menu', 'Open part in new tab'], ['open', 'User Library/ChessSet/library/Felt.mt']]);
  assert.equal(currentPick().made[0], 'knightEyes (BooleanDifference)');
  notePick(null);
  assert.equal(currentPick(), null);
});
