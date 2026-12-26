// Request 43: a face, edge or corner pointed at with the Chat's crosshair shows on the sent message as a chip, live and after a reload.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pickChip, turnPickChips } from './src/chat/picks.js';

const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');

test('a pick from the panel reads as its kind and selector', () => {
  const pick = { kind: 'face', owner: 'plate', solid: 'plate.solid', words: ['top'], meaning: 'the top face', point_mm: [10, 0, 5] };
  assert.deepEqual(pickChip(pick), { kind: 'face', label: 'Face · plate.solid[top]', title: 'The face pointed at in 3D · the top face · at 10, 0, 5 mm' });
  assert.equal(pickChip({ kind: 'edge', owner: 'plate', solid: 'plate.solid', words: ['top', 'front'] }).label, 'Edge · plate.solid[top,front]');
});

test('a pick stored with the turn (the server form) reads the same after a reload', () => {
  const stored = { kind: 'face', feature: 'plate', solid: 'plate.solid', named_by: ['top'], point_mm: [10, 0, 5] };
  assert.equal(pickChip(stored).label, 'Face · plate.solid[top]');
  assert.deepEqual(turnPickChips({ question: 'What is this?', picks: [stored] }).map(chip => chip.label), ['Face · plate.solid[top]']);
});

test('a pick with no words falls back to its feature, then to the point', () => {
  assert.equal(pickChip({ kind: 'corner', owner: 'plate', words: [], point_mm: [1, 2, 3] }).label, 'Corner · plate');
  assert.equal(pickChip({ kind: 'corner', owner: '', words: [], point_mm: [1, 2, 3] }).label, 'Corner · 1, 2, 3 mm');
});

test('turns without picks, and things that are not picks, give no chips', () => {
  assert.deepEqual(turnPickChips({ question: 'x' }), []);
  assert.deepEqual(turnPickChips(null), []);
  assert.deepEqual(turnPickChips({ picks: [{ kind: 'body' }, null, 'x'] }), []);
});

test('the panel sends the pick, keeps it on the turn, shows it on the question and clears the box', () => {
  assert.match(panel, /const sentPick = givenPick \|\| pick, picks = sentPick \? \[sentPick\] : \[\]; if \(!givenPick\) setPick\(null\);/);   // Ask again sends the turn's own pick
  assert.match(panel, /\.\.\.\(sentPick \? \{ pick: sentPick \} : \{\}\)/);   // the request carries it to the model
  assert.match(panel, /let partial = \{ question: message, pictures, picks, marks,/);   // live
  assert.match(panel, /\{ question: message, pictures, picks, note: sentNote, \.\.\.value/);   // answered (the server's stored form wins)
  assert.match(panel, /\{ question: message, pictures, picks, marks, note: sentNote, reply: partial\.text/);   // stopped: pictures and note kept too
  assert.match(panel, /if \(sentPick\) setPick\(sentPick\);/);   // a failed send gives it back, as it gives back the pictures
  assert.equal((panel.match(/<PickChips turn=\{(turn|live)\} \/>/g) || []).length, 2);
});

test('the message being answered shows its pictures and note, not only after the answer (2026-12-10)', () => {
  assert.match(panel, /\{live\.pictures\?\.length > 0 && <div className="mtc-question-files">/);
  assert.match(panel, /\{live\.note && <div className="mtc-question-files">/);
});
