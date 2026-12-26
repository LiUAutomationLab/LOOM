// Direct writing (Preferences > Assistant > Changes the Chat proposes = 'draft'): a change that passes every check goes into the unsaved
// draft by itself, with "Undo any time". The decisions behind that promise, kept pure so node tests hold them (test-chat-auto-apply.mjs):
//   autoApplyDecision  whether an answer's change goes in by itself, or waits on its card (and why)
//   cardRecord/withRecord  what happened to each change card of a turn (turn.applied, keyed by the observation's index; saved on the
//                      turn by the server, so it survives a thread switch and a reload)
//   cardUndo           what a card's own Undo does: take back that change only, never an edit made after it
import { rewindTo } from './slashCommands.js';

export const sameText = (a, b) => String(a || '').replace(/\r\n/g, '\n').trim() === String(b || '').replace(/\r\n/g, '\n').trim();

// The first change of an answer that may go in without a click: built, checked, an edit of this file (not a whole new part) and not like
// one the person rejected before (guards). -1 when there is none.
export function autoChangeIndex(observations = []) {
  return (observations || []).findIndex(item => item?.skill === 'propose_edit' && item.result?.ok && item.result.kind !== 'file' && !(item.result.guards || []).length);
}

// { action: 'none' } nothing to put in by itself; { action: 'apply', index }; { action: 'wait', index, reason } the card waits:
// 'changed' the draft is not the one the question was sent with (the person edited it while the answer was written: putting the change
// in would overwrite that edit), 'blocked' the draft has an edit that does not build yet.
export function autoApplyDecision({ mode, observations, sentSource, currentSource, blocked, live } = {}) {
  // a file still exactly its New file starter (the server marks the change new_file): in by itself whatever the setting, a whole new part
  // included, since the file had nothing to lose (the user, 2026-12-11)
  const fresh = (observations || []).findIndex(item => item?.skill === 'propose_edit' && item.result?.ok && item.result.new_file && !(item.result.guards || []).length);
  const index = fresh >= 0 ? fresh : mode === 'draft' ? autoChangeIndex(observations) : -1;
  if (index < 0) return { action: 'none' };
  if (live) return { action: 'wait', index, reason: 'live' };   // a live build is writing this file: the editor would refuse it (CH-005)
  if (blocked) return { action: 'wait', index, reason: 'blocked' };
  if (!sameText(sentSource, currentSource)) return { action: 'wait', index, reason: 'changed' };
  return { action: 'apply', index };
}

export const WAIT_TEXT = {
  changed: 'Not put in the draft by itself: the draft changed while the answer was written, and putting this in would lose that edit. Ask again on the current draft.',
  blocked: 'Not put in the draft by itself: the draft has an edit that does not build yet. Finish that edit, then Apply.',
  live: 'Waits: a live build is changing this file. Apply it when the build ends.',
};

// The record of a card that went into the draft (or was taken back): what the server keeps on the turn (chat/service.py applied_record).
export const appliedRecord = ({ how, before, after, label, at = new Date().toISOString(), versionBefore = '' }) =>
  ({ how, at, label: label || 'Proposed change', before, after, ...(versionBefore ? { version_before: versionBefore } : {}) });

// A card's record when its change is in the draft (auto or manual); null when it never went in or was undone.
export function cardRecord(turn, index) {
  const record = turn?.applied?.[index] ?? turn?.applied?.[String(index)];
  return record && (record.how === 'auto' || record.how === 'manual') ? record : null;
}

// The turn with one card's record set (null removes it).
export function withRecord(turn, index, record) {
  const applied = { ...(turn?.applied || {}) };
  if (record) applied[String(index)] = record; else delete applied[String(index)];
  return { ...turn, applied };
}

// A card's own Undo. `proposed` is the change's text as the editor took it; `record` the card's saved record (its `before` works after a
// reload, when the in-memory /undo stack is gone). { action: 'undo', before, change, stack } puts `before` back; 'later' when later Chat
// changes sit on top of it (Go back to here takes them all); 'changed' when the draft was edited after it (undo in the editor instead).
export function cardUndo({ stack = [], source = '', proposed = '', record = null } = {}) {
  const step = rewindTo(stack, source, proposed);
  if (step.action === 'rewind' && step.undone.length === 1 && !sameText(source, step.change.after ?? step.change.proposed)) return { action: 'changed', stack };
  if (step.action === 'rewind' && step.undone.length === 1) return { action: 'undo', before: step.change.before, change: step.change, stack: step.stack };
  if (step.action === 'rewind') return { action: 'later', stack };
  if (step.action === 'nothing' && record?.before != null && sameText(source, record.after ?? proposed))
    return { action: 'undo', before: record.before, change: { before: record.before, after: source, proposed, label: record.label || 'the change' }, stack };
  return { action: 'changed', stack };
}

// Restore the draft before this change (CU-030): offered on an applied card whose own Undo cannot take it back (the draft changed since, or
// later Chat changes sit on top), when the turn kept the draft as it was before and that is not the draft now.
export const restoreBeforeOffer = ({ applied, undoable, record, source }) =>
  Boolean(applied && !undoable && typeof record?.before === 'string' && record.before.trim() && !sameText(record.before, source));

// Whose turn is it: a stable React key for a turn of the thread shown now. `epoch` changes whenever another thread is shown, so no card
// keeps the state of the card that stood at the same place in the conversation before (CU-005).
export const turnKey = (epoch, turn, index) => `${epoch}:${turn?.turn_id ?? turn?.slashId ?? `i${index}`}`;

// A question card counts as answered only by a later turn that went to the model (a / command answered by the Studio does not answer it).
export const answeredLater = (turns, index) => turns.slice(index + 1).some(turn => !turn.slash);

// A built part (plan and step-agent cards) replaces the whole draft of the open file (its class takes the file's name): the button says
// so, it asks first when the draft holds a model, and the card's Undo takes it back (CU-020). True when it went in.
export async function replaceDraft(payload, onInsertDraft, plan, ask = text => window.confirm(text)) {
  if (String(payload?.source || '').trim() && !ask(`Replace the whole unsaved draft of ${String(payload?.source_path || 'this file').split('/').pop()} with ${plan.label}? Undo on the card puts it back.`)) return false;
  return Boolean(await onInsertDraft?.(plan));
}
