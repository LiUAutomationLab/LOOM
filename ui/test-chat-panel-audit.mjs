// Chat panel UI audit (CU rows): pictures beyond the limit are said, picks and pictures go with Ask again, one tab's chat answers window
// commands, threads do not leak card state, and the cards that send answers or put text in the draft do it once and can be undone.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { MAX_IMAGES, addRows, droppedText } from './src/chat/attachments.js';
import { pickFromTurn, pickChip } from './src/chat/picks.js';
import { pushChange } from './src/chat/slashCommands.js';
import { readSource } from './testSource.mjs';

const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const panel = read('./src/ChatPanel.jsx');

test('pictures beyond the limit are not added, and the panel says which (CU-011)', () => {
  const picture = name => ({ kind: 'image', name, url: `data:${name}` });
  const pages = [1, 2, 3, 4].map(n => picture(`drawing.pdf p${n}`));
  const { files, dropped } = addRows([], pages);
  assert.equal(files.length, MAX_IMAGES);
  assert.deepEqual(dropped, ['drawing.pdf p4']);
  assert.match(droppedText(dropped), /Only 3 pictures go with one message: drawing\.pdf p4 was not added/);
  const step = { kind: 'step', name: 'part.step' };
  assert.equal(addRows(files, [step]).files.length, 4, 'a STEP file is not a picture');
  assert.deepEqual(addRows(files, [picture('drawing.pdf p1')]).dropped, [], 'the same name replaces its chip');
  assert.match(panel, /addRowsToBox\(rows\)/);
});

test('pasted pictures, all called image.png, stay beside each other', () => {
  const paste = url => ({ kind: 'image', name: 'image.png', url });
  let box = addRows([], [paste('data:a')]).files;
  box = addRows(box, [paste('data:b')]).files;
  box = addRows(box, [paste('data:c')]).files;
  assert.deepEqual(box.map(item => [item.name, item.url]), [['image.png', 'data:a'], ['image 2.png', 'data:b'], ['image 3.png', 'data:c']]);
  assert.equal(addRows(box, [paste('data:b')]).files.length, 3, 'the same picture again is there once');
  const step = size => ({ kind: 'step', name: 'part.step', size });
  assert.deepEqual(addRows([step(1)], [step(2)]).files, [step(2)], 'a STEP file of the same name is the newer one');
});

test('a stored pick reads as a live one, to send again or put back in the box (CU-010)', () => {
  const stored = { kind: 'edge', feature: 'plate', solid: 'plate.solid', named_by: ['top', 'front'], point_mm: [1, 2, 3] };
  const pick = pickFromTurn(stored);
  assert.deepEqual([pick.owner, pick.words, pick.selector, pick.point_mm], ['plate', ['top', 'front'], 'plate.solid[top,front]', [1, 2, 3]]);
  assert.equal(pickChip(pick).label, pickChip(stored).label);
  const live = { kind: 'face', owner: 'p', words: [], point_mm: [0, 0, 0] };
  assert.equal(pickFromTurn(live), live);
  assert.equal(pickFromTurn({ kind: 'nothing' }), null);
  assert.match(panel, /send\(turn\.question, turn\.action \|\| undefined, true, turnAttachments\(turn\)[,)]/, 'Ask again sends the pictures and the pick');   // (and a one-time model, CH-023)
  assert.match(panel, /onClick=\{\(\) => editTurn\(turn\)\}/, 'Edit your message puts them back as chips');
});

test('a failed send gives the note back; a project change clears what waits in the box (CU-012, CU-013)', () => {
  assert.match(panel, /if \(sentNote\) \{ setNote\(sentNote\); noteRef\.current = sentNote; \}/);
  assert.match(panel, /setFiles\(\[\]\); filesRef\.current = \[\]; setNote\(null\); noteRef\.current = null; setNoteOpen\(false\);\s*\}, \[storageKey\]\)/);
});

test('Continue after Stop goes on in the conversation the stopped turn was saved in, with what was written as continue_from (CU-014)', () => {
  assert.match(panel, /const continueStopped = \(\) =>/);
  assert.match(panel, /continue_from: written/);
  assert.match(panel, /event\.type === 'thread'/);
  assert.match(panel, /if \(partial\.thread && !threadId\) \{ setThreadId\(partial\.thread\)/);
  assert.doesNotMatch(panel, /onClick=\{\(\) => send\('Please continue from where you stopped\.'\)\}/);
});

test('no new thread or other thread while an answer streams; loading a thread is not pending (CU-006, CU-007)', () => {
  const choose = panel.slice(panel.indexOf('const chooseThread = async id'), panel.indexOf('const removeThread'));
  assert.match(choose, /if \(pendingRef\.current\) return false;/);
  assert.match(choose, /setRestoring\(true\)/);
  assert.doesNotMatch(choose, /setPending\(/);
  assert.match(panel, /command\.name === 'new' && pending/);
  assert.match(read('./src/chat/HistoryPop.jsx'), /disabled=\{pending\} title=\{pending \? 'Stop the answer first'/);
});

test('only the active tab answers window commands and pointing (CU-008, CU-009, CU-028)', () => {
  assert.match(panel, /if \(!activeRef\.current\) return; commandRef\.current = event\.detail/);
  assert.match(panel, /!visible \|\| !active \|\| \(!canSend && command\.mode !== 'draft'\)/);
  assert.match(panel, /if \(!visible \|\| !active \|\| !enabled/, 'a hidden tab does not read the model on every edit');
  assert.match(panel, /new CustomEvent\('mt-chat-point-fix', \{ detail: \{ path: sourcePath \} \}\)/);
  assert.match(panel, /if \(event\.detail\?\.path != null && event\.detail\.path !== sourcePath\) return;/);
  assert.match(read('./src/chat/HistoryPop.jsx'), /new CustomEvent\('mt-chat-open-thread'/);
  assert.match(panel, /window\.addEventListener\('mt-chat-open-thread', on\)/);
});

test('Escape stops the answer only when nothing else took it (CU-027)', () => {
  assert.match(panel, /!event\.defaultPrevented && !pickingRef\.current/);
});

test('an automatic write keeps the view and leaves a receipt with Undo; a warning is a hint (CU-024)', () => {
  assert.match(panel, /className="chat-undo mtc-receipt"/);
  assert.match(panel, /setHint\(hookWarning \? `Put in the draft\. \$\{hookWarning\}` : ''\)/);
  assert.match(read('./src/LibraryWorkspace.jsx'), /if \(!plan\.auto\) \(onShowSplit \|\| onShowSource\)\?\.\(\)/);
});

test('question, plan and request cards: answered once, never guessed, no stolen keys (CU-017, 018, 026, 031)', () => {
  const card = read('./src/chat/QuestionCard.jsx');
  assert.match(card, /Answered in the next message\./);
  assert.match(card, /if \(!answered && fresh && !typing\(\)\)/);
  assert.doesNotMatch(card, /role="radio"/);
  const guided = read('./src/chat/GuidedPart.jsx');
  assert.match(guided, /\[sent, setSent\] = useState\(Boolean\(answeredLater\)\)/);
  assert.match(guided, /\[sent, setSent\] = useState\(Boolean\(answered\)\)/);
  assert.match(panel, /answered: answeredLater\(turns, index\)/);
});

test('step-agent card retries a lost status and stops the header spinner (CU-019); built parts say they replace the draft (CU-020)', () => {
  const guided = read('./src/chat/GuidedPart.jsx');
  assert.match(guided, /if \(failures < 3\) timer = window\.setTimeout\(poll, 1000 \* 2 \*\* \(failures - 1\)\)/);
  assert.match(guided, /else \{ setError\(failure\.message\); setLost\(true\); tasks\.finish\(job\); \}/);
  assert.doesNotMatch(guided, /'Add to this file'/);
  assert.match(guided, /'Replace this file’s draft'/);
});

test('a failed try is In the draft only when it went in, and has an Undo (CU-021); the live line is not a live region (CU-025)', () => {
  const tries = read('./src/chat/FailedTries.jsx');
  assert.match(tries, /if \(await onInsertDraft\(\{[^]*?\}\)\) setOpened\(true\)/);
  assert.match(tries, /onUndoInsert\(draft\.proposed_source/);
  assert.doesNotMatch(read('./src/chat/Working.jsx'), /className="mtc-work live" role="status" aria-live="polite"/);
});

test('a proposal rebuilt from a drawing answer is judged against the draft it was built on (CU-022)', () => {
  assert.match(panel, /onRebuilt=\{next => \{ setResult\(next\); setRebuiltOn\(payload\?\.source \?\? ''\); \}\}/);
  assert.match(panel, /const stale = rebuiltOn != null \? !sameText\(rebuiltOn, payload\?\.source\) : turnStale;/);
});

test('Undo, /undo and Go back to here tell the change’s run it left the draft; /redo applies it again (CU-016)', () => {
  assert.deepEqual(pushChange([], { before: 'a', proposed: 'b', label: 'x', run: { id: 'r1', project: 'P' } }).at(-1).run, { id: 'r1', project: 'P' });
  assert.equal(pushChange([], { before: 'a', label: 'x' }).at(-1).run, undefined);
  assert.match(panel, /const markUndone = run => run && api\('\/api\/harness\/runs\/chat-applied'.*undo: true/);
  assert.match(panel, /markUndone\(step\.change\.run \|\| run\)/);
  assert.match(panel, /step\.undone\.forEach\(change => markUndone\(change\.run\)\)/);
  assert.match(panel, /markApplied\(step\.change\.run\);   \/\/ the run is applied again/);
});

test('a draft that does not build does not lock the Chat: the build error goes with the question, nothing goes in by itself (CU-021)', () => {
  const workspace = read('./src/LibraryWorkspace.jsx');
  assert.match(workspace, /blocked=\{editing\.pending\} draftError=\{validationError \|\| ''\}/);
  assert.match(panel, /draft_error: String\(draftError\)\.slice\(0, 1500\)/);
  assert.match(panel, /blockedRef\.current = blocked \|\| Boolean\(draftError\)/);
  assert.match(panel, /The draft does not build\. The Chat sees the error and can fix it/);
});
