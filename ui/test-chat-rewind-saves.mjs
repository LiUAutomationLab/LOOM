// Rewind across saves on a Chat change card (src/chat/rewindSaves.js): when the card offers "Restore the version before this change",
// what it asks the Studio, and the card's states up to "restored".
import test from 'node:test';
import assert from 'node:assert/strict';
import { offersRestore, projectFile, restoreRequest, restoreStep, restoredLabel } from './src/chat/rewindSaves.js';

test('offered only when the draft can no longer take the applied change back', () => {
  const base = { applied: true, kind: 'edit', project: 'Ribs', canUndo: false, canRewind: false };
  assert.equal(offersRestore(base), true);
  assert.equal(offersRestore({ ...base, canRewind: true }), false, 'Go back to here still works on the draft');
  assert.equal(offersRestore({ ...base, canUndo: true }), false, 'the card Undo still works');
  assert.equal(offersRestore({ ...base, applied: false }), false);
  assert.equal(offersRestore({ ...base, kind: 'file' }), false, 'a new file has no version before');
  assert.equal(offersRestore({ ...base, project: '' }), false, 'outside a User Library project there is no history');
  assert.equal(offersRestore({ ...base, canRewind: true, state: { step: 'restored', version: 'abc1234' } }), true, 'an answered card keeps its answer');
});

test('the project and file come from the source path', () => {
  assert.deepEqual(projectFile('User Library/Ribs/parts/Rib.mt'), { project: 'Ribs', path: 'parts/Rib.mt' });
  assert.equal(projectFile('Standard Library/Rib.mt'), null);
  assert.equal(projectFile(''), null);
});

test('the request carries the recorded version, else the time, and confirm', () => {
  assert.deepEqual(restoreRequest({ project: 'Ribs', path: 'Ribs.mt', versionBefore: 'abc1234', appliedAt: '2026-12-09T10:00:00Z' }),
    { project: 'Ribs', path: 'Ribs.mt', version: 'abc1234', appliedAt: '2026-12-09T10:00:00Z', confirm: false });
  assert.deepEqual(restoreRequest({ project: 'Ribs', path: 'Ribs.mt', appliedAt: 'T' }, true), { project: 'Ribs', path: 'Ribs.mt', appliedAt: 'T', confirm: true });
});

test('found: preview with what restoring undoes, then restored', () => {
  let state = restoreStep(undefined, { type: 'check' });
  assert.equal(state.step, 'checking');
  state = restoreStep(state, { type: 'answer', answer: { found: true, version: 'abc1234', ago: '5 minutes ago', saved_since: 2, undoes: ['sets rib7 back (ox 40 mm)'], model: { summary: 'changed rib7' } } });
  assert.deepEqual(state, { step: 'preview', version: 'abc1234', ago: '5 minutes ago', subject: '', undoes: ['sets rib7 back (ox 40 mm)'], summary: 'changed rib7', savedSince: 2 });
  state = restoreStep(state, { type: 'confirm' });
  assert.equal(state.step, 'restoring');
  assert.equal(restoreStep(state, { type: 'cancel' }).step, 'restoring', 'cannot cancel half way');
  state = restoreStep(state, { type: 'restored' });
  assert.deepEqual(state, { step: 'restored', version: 'abc1234' });
  assert.equal(restoreStep(state, { type: 'check' }), state, 'a restored card stays restored');
  assert.equal(restoredLabel('abc1234', 'Hole added'), 'Version abc1234 (before “Hole added”)');
});

test('nothing to restore says why; a failed restore can go back to the preview', () => {
  const none = restoreStep({ step: 'checking' }, { type: 'answer', answer: { found: false, reason: 'no-history', message: 'Ribs keeps no version history.' } });
  assert.deepEqual(none, { step: 'none', message: 'Ribs keeps no version history.' });
  assert.equal(restoreStep(none, { type: 'cancel' }).step, 'idle');
  const preview = { step: 'preview', version: 'abc1234', undoes: [] };
  const failed = restoreStep(restoreStep(preview, { type: 'confirm' }), { type: 'fail', message: 'Git did not answer in time.' });
  assert.equal(failed.step, 'error');
  assert.deepEqual(failed.back, { ...preview, step: 'preview' });
  assert.equal(restoreStep({ step: 'checking' }, { type: 'fail' }).back, null);
});
