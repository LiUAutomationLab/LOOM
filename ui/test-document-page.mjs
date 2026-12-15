import test from 'node:test';
import assert from 'node:assert/strict';
import { changedPaths, draftFor, isChanged, keepDraft, redone, typed, undone } from './src/documents/documentDraft.js';
import { paperOf, readableDate, requirementText, sender } from './src/documents/pageKinds.js';

const doc = (source, content_hash, path = 'a.mt') => ({ path, source, content_hash });

test('typing, undo and redo; letters typed together are one step', () => {
  let draft = typed(draftFor(doc('ab', '1'), new Map()), 'abc', 1000);
  draft = typed(draft, 'abcd', 1200);
  assert.equal(undone(draft).text, 'ab');
  assert.equal(redone(undone(draft)).text, 'abcd');
  assert.equal(undone(typed(draft, 'abcde', 5000)).text, 'abcd');
});

test('a draft outlives leaving the document, follows the file when unchanged, and is never overwritten when changed', () => {
  const drafts = new Map();
  keepDraft('a.mt', typed(draftFor(doc('one', '1'), drafts), 'two'), drafts);
  assert.equal(draftFor(doc('one', '1'), drafts).text, 'two');
  assert.deepEqual([...changedPaths(drafts)], ['a.mt']);
  const conflict = draftFor(doc('three', '3'), drafts);   // changed on disk too: the text stays, with the old hash, so saving is refused
  assert.deepEqual([conflict.text, conflict.base], ['two', '1']);
  const saved = draftFor(doc('two', '2'), drafts);
  assert.equal(isChanged(saved), false);
  assert.equal(undone(saved).text, 'one');
  assert.equal(draftFor(doc('four', '4'), drafts).text, 'four');
});

test('each kind of document gets its paper', () => {
  assert.equal(paperOf({ profile: 'norm' }), 'standard');
  assert.equal(paperOf({ profile: 'narr', genre: 'report' }), 'report');
  assert.equal(paperOf({ profile: 'conv' }), 'mail');
  assert.equal(paperOf({ profile: 'conv', documentType: 'Documents.Types.Correspondence.MeetingMinutes' }), 'report');
  assert.equal(paperOf({ profile: 'narr', genre: 'note' }), 'note');
  assert.equal(paperOf({ profile: 'norm', documentType: 'Documents.Types.Design.AssemblyDrawing' }), 'sheet');
  assert.equal(paperOf({ profile: 'draw' }), 'sheet');
  assert.equal(paperOf(), 'report');
});

test('a requirement reads as a sentence and keeps its limit', () => {
  assert.equal(requirementText({ title: 'Torque, upper', modality: 'shall', check: { op: '<=', limit: 28, unit: 'Nm' } }), 'Torque, upper: shall be at most 28 Nm.');
  assert.equal(requirementText({ title: 'x', statement: 'The drawing shall state it.' }), 'The drawing shall state it.');
  assert.equal(requirementText({ title: 'No limit here' }), 'No limit here.');
});

test('dates keep the time the document states, and senders get a name', () => {
  assert.equal(readableDate('2026-04-28T09:10:00+02:00'), '28 April 2026, 09:10');
  assert.equal(readableDate('spring 2026'), 'spring 2026');
  assert.deepEqual(sender('Ann Berg <ann@example.com>'), { name: 'Ann Berg', mail: 'ann@example.com', letters: 'AB' });
  assert.equal(sender('production@example.com').letters, 'PR');
});
