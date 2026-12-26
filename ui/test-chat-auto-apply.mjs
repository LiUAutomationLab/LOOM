// Direct writing (assistant.chatChanges = 'draft', the default): when an answer's change goes into the draft by itself, the card's own
// Undo, and the record kept on the turn (src/chat/autoApply.js; audit CU-001, 002, 003, 004, 005, 015, 023, 029).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { WAIT_TEXT, answeredLater, appliedRecord, autoApplyDecision, autoChangeIndex, cardRecord, cardUndo, restoreBeforeOffer, turnKey, withRecord } from './src/chat/autoApply.js';
import { pushChange } from './src/chat/slashCommands.js';

const edit = (extra = {}) => ({ skill: 'propose_edit', result: { ok: true, kind: 'edit', proposed_source: 'MT A { hole }', guards: [], ...extra } });
const inspect = { skill: 'inspect_model', result: {} };

test('a change that passed every check goes in by itself only in draft mode, on the draft the question was sent with', () => {
  const base = { mode: 'draft', observations: [inspect, edit()], sentSource: 'MT A { }', currentSource: 'MT A { }\r\n', blocked: false };
  assert.deepEqual(autoApplyDecision(base), { action: 'apply', index: 1 });
  assert.deepEqual(autoApplyDecision({ ...base, mode: 'ask' }), { action: 'none' }, 'Ask before applying waits for Apply');
  assert.deepEqual(autoApplyDecision({ ...base, currentSource: 'MT A { width = 40 }' }), { action: 'wait', index: 1, reason: 'changed' },
    'the person edited the draft while the answer was written: that edit is never overwritten');
  assert.deepEqual(autoApplyDecision({ ...base, blocked: true }), { action: 'wait', index: 1, reason: 'blocked' });
  assert.deepEqual(autoApplyDecision({ ...base, live: true }), { action: 'wait', index: 1, reason: 'live' }, 'a live build is writing the file: the editor would refuse it (CH-005)');
  assert.ok(WAIT_TEXT.live);
});

test('only a checked edit of this file without guards goes in by itself', () => {
  assert.equal(autoChangeIndex([edit({ kind: 'file' })]), -1, 'a whole new part replaces the file: it waits');
  assert.equal(autoChangeIndex([edit({ guards: [{ message: 'like one you rejected' }] })]), -1);
  assert.equal(autoChangeIndex([edit({ ok: false })]), -1);
  assert.equal(autoChangeIndex([edit({ ok: false }), inspect, edit(), edit()]), 2, 'the first passing change, and only that one');
  assert.deepEqual(autoApplyDecision({ mode: 'draft', observations: [inspect] }), { action: 'none' });
});

test('the record is per card, so a second proposal of the turn is not marked applied', () => {
  let turn = { turn_id: 7, observations: [edit(), edit()] };
  turn = withRecord(turn, 0, appliedRecord({ how: 'auto', before: 'MT A { }', after: 'MT A { hole }', label: 'Hole', at: 'T' }));
  assert.equal(cardRecord(turn, 0).how, 'auto');
  assert.equal(cardRecord(turn, 1), null);
  assert.equal(cardRecord({ applied: { 0: { how: 'manual' } } }, 0).how, 'manual', 'records read back from the server have string keys');
  assert.equal(cardRecord(withRecord(turn, 0, { ...cardRecord(turn, 0), how: 'undone' }), 0), null, 'an undone change is not applied');
  assert.deepEqual(withRecord(turn, 0, null).applied, {});
});

test("a card's Undo takes back its own change, and only while nothing came after it", () => {
  const stack = pushChange([], { before: 'MT A { }', proposed: 'MT A { hole }', label: 'Hole' });
  const undo = cardUndo({ stack, source: 'MT A { hole }', proposed: 'MT A { hole }' });
  assert.equal(undo.action, 'undo');
  assert.equal(undo.before, 'MT A { }');
  assert.deepEqual(undo.stack, []);
  assert.equal(cardUndo({ stack, source: 'MT A { hole width = 40 }', proposed: 'MT A { hole }' }).action, 'changed', 'an edit after it is never lost');
  const two = pushChange(stack, { before: 'MT A { hole }', proposed: 'MT A { hole fillet }', label: 'Fillet' });
  assert.equal(cardUndo({ stack: two, source: 'MT A { hole fillet }', proposed: 'MT A { hole }' }).action, 'later', 'the /param card Undo no longer takes the newest change');
  assert.equal(cardUndo({ stack: two, source: 'MT A { hole fillet }', proposed: 'MT A { hole fillet }' }).action, 'undo');
});

test('after a reload the saved record still undoes the change while the draft is as it left it', () => {
  const record = { how: 'auto', before: 'MT A { }', after: 'MT A { hole }', label: 'Hole' };
  const undo = cardUndo({ stack: [], source: 'MT A { hole }', proposed: 'MT A { hole }', record });
  assert.equal(undo.action, 'undo');
  assert.equal(undo.before, 'MT A { }');
  assert.equal(undo.change.after, 'MT A { hole }', 'goes on the /redo list');
  assert.equal(cardUndo({ stack: [], source: 'MT A { hole, saved and edited }', proposed: 'MT A { hole }', record }).action, 'changed');
  assert.equal(cardUndo({ stack: [], source: 'MT A { hole }', proposed: 'MT A { hole }' }).action, 'changed', 'no record, no stack: nothing to put back');
});

test('turn keys change with the thread shown, so cards never keep another thread’s state', () => {
  assert.notEqual(turnKey(1, { turn_id: 4 }, 1), turnKey(2, { turn_id: 4 }, 1));
  assert.equal(turnKey(3, { slashId: 'slash-1' }, 0), '3:slash-1');
  assert.equal(turnKey(3, {}, 2), '3:i2');
});

test('a question card is answered by a later model turn, not by a / command', () => {
  const turns = [{ question: 'q' }, { question: '/help', slash: {} }];
  assert.equal(answeredLater(turns, 0), false);
  assert.equal(answeredLater([...turns, { question: 'M8' }], 0), true);
});

test('the Chat panel wires it: per-card records, Undo on an applied card, the current draft compared before writing', () => {
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /autoApplyDecision\(\{/, 'send() asks the helper');
  assert.match(panel, /currentSource: sourceRef\.current/, 'the draft as it is now, not the closure of the render that sent the question');
  assert.match(panel, /changes: getSetting\('assistant\.chatChanges'\)/, 'the server is told how changes are applied');
  assert.doesNotMatch(panel, /autoApplied: turn\.autoApplied/, 'no per-turn flag on every card');
  assert.match(panel, /\{applied && <button type="button" className="button" disabled=\{!undoable\}/, 'an applied card (auto too) shows Undo');
  assert.match(panel, /key=\{turnKey\(epoch, turn, index\)\}/);
  const workspace = readFileSync(new URL('./src/LibraryWorkspace.jsx', import.meta.url), 'utf8');
  assert.match(workspace, /<ChatPanel active=\{active\}/, 'only the active tab answers window commands (CU-008)');
});

test('a built part replaces the draft only after a yes when the draft holds a model', async () => {
  const { replaceDraft } = await import('./src/chat/autoApply.js');
  const plans = [], insert = async plan => { plans.push(plan); return { before: '', after: plan.proposed_source }; };
  assert.equal(await replaceDraft({ source: 'MT Beam { }', source_path: 'User Library/P/Beam.mt' }, insert, { proposed_source: 'MT Bracket { }', label: 'Bracket' }, () => false), false);
  assert.equal(plans.length, 0);
  assert.equal(await replaceDraft({ source: '  ' }, insert, { proposed_source: 'MT Bracket { }', label: 'Bracket' }, () => { throw new Error('not asked'); }), true);
  assert.equal(await replaceDraft({ source: 'MT Beam { }' }, async () => false, { label: 'x' }, () => true), false, 'refused by the rules');
});

test('a card whose Undo cannot take it back alone offers the draft before it, from the turn (CU-030)', () => {
  const record = appliedRecord({ how: 'manual', before: 'MT A { x }', after: 'MT A { y }', label: 'y' });
  assert.equal(restoreBeforeOffer({ applied: true, undoable: false, record, source: 'MT A { y; z }' }), true);   // edited since: Undo refuses
  assert.equal(restoreBeforeOffer({ applied: true, undoable: true, record, source: 'MT A { y }' }), false);    // Undo does it
  assert.equal(restoreBeforeOffer({ applied: false, undoable: false, record, source: 'MT A { z }' }), false);
  assert.equal(restoreBeforeOffer({ applied: true, undoable: false, record: { ...record, before: undefined }, source: 'z' }), false);   // an old turn kept no draft
  assert.equal(restoreBeforeOffer({ applied: true, undoable: false, record, source: 'MT A { x }\r\n' }), false);   // already the draft before
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /Restore the draft before this change/);
  assert.match(panel, /onInsertDraft\?\.\(\{ proposed_source: record\.before/);
  assert.match(panel, /canRewind=\{canRewind\} onInsertDraft=\{onInsertDraft\}/);   // the card's restore buttons reach the draft
});

test('a change to a file that is still its New file starter goes in by itself in ask mode too, a whole new part included', () => {
  const part = edit({ kind: 'file', new_file: true });
  const base = { mode: 'ask', observations: [inspect, part], sentSource: 'MT A { }', currentSource: 'MT A { }', blocked: false };
  assert.deepEqual(autoApplyDecision(base), { action: 'apply', index: 1 });
  assert.deepEqual(autoApplyDecision({ ...base, currentSource: 'MT A { width = 40 }' }), { action: 'wait', index: 1, reason: 'changed' },
    'an edit made while the answer was written is still never overwritten');
  assert.deepEqual(autoApplyDecision({ ...base, observations: [inspect, edit({ kind: 'file' })] }), { action: 'none' },
    'a whole new part over a file with work in it still waits for Apply');
  assert.deepEqual(autoApplyDecision({ ...base, observations: [inspect, edit({ kind: 'file', new_file: true, guards: [{ rule: 'x' }] })] }), { action: 'none' });
});
