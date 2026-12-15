import assert from 'node:assert/strict';
import { describeNotice, describeProblem } from './src/notices/describeProblem.js';
import { FOLD_MS, LOG_KEPT, ROUTINE_MS, autoMsFor, emptyNotices, isRoutine, reduce, unreadCount } from './src/notices/noticeStore.js';

// the message from the screenshot, as the server words it now and as it used to
const busy = describeProblem('A run is already in progress on Table.mt (47 of 120 designs). Cancel it or wait for it to finish.');
assert.equal(busy.kind, 'warning');
assert.equal(busy.title, 'An optimisation is already running');
assert.match(busy.message, /Table\.mt: 47 of 120 designs done/);
assert.deepEqual(busy.actions.map(a => a.id), ['optimise.cancel', 'optimise.show']);
const old = describeProblem('A run is already in progress. Cancel it or wait for it to finish.');
assert.equal(old.title, 'An optimisation is already running');
assert.ok(old.actions.length === 2);

assert.equal(describeProblem('Unknown endpoint').title, 'Studio is out of date');
assert.equal(describeProblem('TypeError: Failed to fetch').title, 'Cannot reach Studio');
assert.equal(describeProblem('Your browser blocked the pop-out window. Allow pop-ups for this local app and try again.').kind, 'warning');
assert.equal(describeProblem('Model connection failed. Check local chat configuration, endpoint and model availability.').actions[0].id, 'prefs.assistant');

// anything unknown is still shown, long or multi-line text moves to details
const plain = describeProblem('Port 3031 is busy.');
assert.deepEqual([plain.kind, plain.message, plain.detail], ['error', 'Port 3031 is busy.', undefined]);
const multi = describeProblem('Could not build the model.\nLine 4: unexpected token\nLine 9: unclosed block');
assert.equal(multi.message, 'Could not build the model.');
assert.match(multi.detail, /Line 9/);
const longProblem = describeProblem('x'.repeat(300));
assert.ok(longProblem.message.length <= 160 && longProblem.detail.length === 300);
assert.equal(describeProblem('').message, 'No reason was given.');
assert.equal(describeProblem(null).kind, 'error');

assert.equal(describeNotice('Design 5 applied to the model as an unsaved change.').kind, 'success');
assert.equal(describeNotice('MT file path copied.').kind, 'success');
assert.equal(describeNotice('Select an object first.').kind, 'info');
// a done-word in a sentence about something missing does not make it a success (it showed as a green "Done")
assert.equal(describeNotice('No saved views yet: View > Save view keeps the current camera under a name.').kind, 'info');
assert.equal(describeNotice('Saving no longer writes the original file.').kind, 'info');
assert.equal(describeNotice('Opened Bracket.mt and applied the layout.').kind, 'success');
assert.equal(describeNotice('Created User Library/X/X.mt.', 'info').kind, 'info', 'the caller can say the kind');

// store: one routine line, one problem line that folds into the bell, everything in the list
const add = (state, id, input) => reduce(state, { type: 'add', id, time: 1000 + id, input });
let state = emptyNotices();
state = add(state, 1, { kind: 'success', message: 'MT file saved.', source: 'notice' });
state = add(state, 2, { kind: 'success', message: 'Created X.', source: 'notice' });
assert.deepEqual(state.shown.map(n => n.message), ['Created X.'], 'a new routine line replaces the one showing');
assert.deepEqual(state.log.map(n => n.message), ['Created X.', 'MT file saved.'], 'both are in the list, newest first');
assert.equal(unreadCount(state), 0, 'routine news is never unread');
state = add(state, 3, { kind: 'success', message: 'Created X.', source: 'notice' });
assert.deepEqual([state.shown.length, state.shown[0].count, state.log.length, state.log[0].count], [1, 2, 2, 2], 'a repeat counts up');
state = add(state, 4, { kind: 'error', message: 'boom', source: 'problem', actions: [{ id: 'help.explain', label: 'Explain' }] });
assert.ok(isRoutine(state.shown[0]) && !isRoutine(state.shown[1]), 'routine news and a problem show together');
assert.equal(unreadCount(state), 0, 'a problem on screen is not counted by the bell as well');
assert.equal(state.shown.find(n => n.message === 'boom').autoMs, FOLD_MS, 'a problem folds after a while instead of staying');
state = add(state, 5, { kind: 'warning', message: 'w1', source: 'problem' });
state = add(state, 6, { kind: 'error', message: 'e2', source: 'problem' });
assert.deepEqual(state.shown.filter(n => !isRoutine(n)).map(n => n.message), ['e2'], 'one problem at a time: the older ones fold');
assert.equal(unreadCount(state), 2, 'the folded ones are unread in the bell');
state = reduce(state, { type: 'fold', id: 6 });
assert.ok(!state.shown.some(n => n.id === 6) && unreadCount(state) === 3, 'folding by time moves it to the bell, unread');
state = add(state, 61, { kind: 'error', message: 'e3', source: 'problem' });
state = reduce(state, { type: 'dismiss', id: 61 });
assert.equal(unreadCount(state), 3, 'closing a problem by hand marks it read');
state = reduce(state, { type: 'seen' });
assert.equal(unreadCount(state), 0, 'opening the list reads them all');
state = add(state, 7, { kind: 'error', message: 'stale', source: 'problem' });
state = reduce(state, { type: 'clear', source: 'problem' });
assert.ok(!state.shown.some(n => n.source === 'problem') && unreadCount(state) === 0 && state.log.some(n => n.message === 'stale'), 'a cleared problem leaves the screen and the count, not the list');
assert.ok(state.shown.some(n => n.message === 'Created X.'), 'clearing problems keeps the routine line');
state = reduce(state, { type: 'forget' });
assert.deepEqual(state.log, []);
let long = emptyNotices();
for (let i = 1; i <= LOG_KEPT + 5; i++) long = add(long, i, { kind: 'info', message: 'n' + i });
assert.equal(long.log.length, LOG_KEPT, 'the list keeps the last ' + LOG_KEPT);
assert.equal(long.log[0].message, 'n' + (LOG_KEPT + 5));
// timing
assert.ok(autoMsFor('success', 'MT file saved.') >= 1400 && autoMsFor('success', 'MT file saved.') < 2000, 'a short line stays under 2 s');
assert.ok(autoMsFor('info', 'x'.repeat(80)) > autoMsFor('info', 'x'.repeat(20)), 'a longer line stays longer');
const saved = { kind: 'success', message: 'MT file saved.' }, twice = add(add(emptyNotices(), 1, saved), 2, saved);
assert.deepEqual([twice.shown[0].count, twice.shown[0].stamp], [2, 1], 'a repeat counts up and does not restart the time');
const bad = { kind: 'error', message: 'boom' };
assert.equal(add(add(emptyNotices(), 1, bad), 2, bad).shown[0].stamp, 2, 'a problem that comes again starts its time again');
assert.equal(autoMsFor('info', 'x'.repeat(500)), ROUTINE_MS.max, 'a long line stays at most 3.5 s');
assert.equal(autoMsFor('error', 'boom'), FOLD_MS);
assert.equal(add(emptyNotices(), 1, { kind: 'warning', message: 'w', sticky: true }).shown[0].autoMs, 0, 'sticky stays');
assert.equal(add(emptyNotices(), 1, { kind: 'bogus', message: 'x' }).shown[0].kind, 'info');
assert.ok(!isRoutine(add(emptyNotices(), 1, { kind: 'info', message: 'x', actions: [{ id: 'a', label: 'A' }] }).shown[0]), 'a note with buttons is not routine');
console.log('notices ok');
