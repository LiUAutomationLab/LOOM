// The live build card's list of what an agent thought and did (chat/buildTimeline.js, 2026-12-13: a build with OpenCode showed no thinking and no tool calls)
import assert from 'node:assert/strict';
import test from 'node:test';
import { buildView, keepBuildView, latestOf, nowOf, planLine, targetOf, timelineOf } from './src/chat/buildTimeline.js';

const tool = (i, name, look, args = {}, state = 'ok', result = '') => [{ i, kind: 'tool', tool: name, label: name.replace('_', ' '), look, args, state: 'running' }, ...(state === 'running' ? [] : [{ i, kind: 'done', state, result, seconds: 0.1 }])];

test('thinking, words and calls keep their order, and a change says what it changed', () => {
  const rows = timelineOf([{ i: 0, kind: 'thinking', text: 'The plate is too thin.' }, { i: 1, kind: 'note', text: 'Making it thicker.' }, ...tool(2, 'draft_apply', 'build', { command: 'module.edit' })],
    [{ index: 1, tool: 'draft_apply', label: 'edit base: sizeZ 12 mm' }]);
  assert.deepEqual(rows.map(row => row.kind), ['thinking', 'note', 'tool']);
  assert.equal(rows[2].did, 'edit base: sizeZ 12 mm');
});
test('reads after each other are one row; changes and failures keep their own', () => {
  const rows = timelineOf([...tool(0, 'mt_describe', 'read', { class: 'A.B' }), ...tool(1, 'mt_describe', 'read', { class: 'C.D' }), ...tool(2, 'mt_describe', 'read', { class: 'X' }, 'failed', 'no such class'), ...tool(3, 'draft_insert', 'build', { name: 'a' }), ...tool(4, 'draft_insert', 'build', { name: 'b' })]);
  assert.deepEqual(rows.map(row => [row.target, row.count, row.state]), [['A.B, C.D', 2, 'ok'], ['X', 1, 'failed'], ['a', 1, 'ok'], ['b', 1, 'ok']]);
});
test('a failed change does not take the label of the one that worked', () => {
  const rows = timelineOf([...tool(0, 'draft_apply', 'build', {}, 'failed', 'bad'), ...tool(1, 'draft_apply', 'build')], [{ tool: 'draft.apply', label: 'set width 80 mm' }]);
  assert.deepEqual(rows.map(row => row.did), [undefined, 'set width 80 mm']);
});
test('the answer under the card is not written twice', () => {
  assert.equal(timelineOf([{ i: 0, kind: 'note', text: 'It is 12 mm  thick.' }], [], 'It is 12 mm thick.').length, 0);
});
test('the line of what it does now names the running call, else its own state', () => {
  assert.deepEqual(nowOf(timelineOf(tool(0, 'view_look', 'look', { direction: 'iso' }, 'running'))), { text: 'view look: iso', look: 'look' });
  assert.deepEqual(nowOf([], 'Thinking…'), { text: 'Thinking', look: 'think' });
  assert.equal(targetOf({ name: 'x'.repeat(80) }).length, 46);
});

test('the to-do calls are left out: the card shows the list itself', () => {
  const rows = timelineOf([{ i: 0, kind: 'tool', tool: 'todo_write', label: 'To-do list', look: 'plan', state: 'ok' }, { i: 1, kind: 'tool', tool: 'part_cut', label: 'Cut', look: 'build', state: 'ok' }]);
  assert.deepEqual(rows.map(row => row.label), ['Cut']);
});
test('the to-do list is one line: the item it works on, else the next one', () => {
  const todos = [{ text: 'base', status: 'done' }, { text: 'slot', status: 'in_progress' }, { text: 'old idea', status: 'dropped' }, { text: 'fillets', status: 'pending' }];
  assert.deepEqual(planLine(todos), { at: 2, all: 3, text: 'slot' });
  assert.deepEqual(planLine([{ text: 'base', status: 'done' }, { text: 'holes', status: 'pending' }]), { at: 2, all: 2, text: 'holes' });
  assert.deepEqual(planLine([{ text: 'base', status: 'done' }]), { at: 1, all: 1, text: '' });
});
test('the Latest view keeps the newest finished rows, counts the earlier ones and is remembered', () => {
  const rows = timelineOf([{ i: 0, kind: 'thinking', text: 'a' }, ...['a', 'b', 'c'].flatMap((name, i) => tool(i + 1, 'draft_insert', 'build', { name })), ...tool(4, 'view_look', 'look', {}, 'running')]);
  assert.deepEqual([latestOf(rows).shown.map(row => row.target), latestOf(rows).earlier], [['a', 'b', 'c'], 1]);      // the running call is on the status line
  assert.deepEqual(latestOf([]), { shown: [], earlier: 0 });
  const kept = {}, store = { getItem: key => kept[key] ?? null, setItem: (key, value) => { kept[key] = value; } };
  assert.equal(buildView(store), 'all'); keepBuildView('latest', store); assert.equal(buildView(store), 'latest');
  assert.equal(buildView({ getItem() { throw new Error('private'); } }), 'all');
});
test('the build card has no list sizing of its own: its steps grow in the Chat, which follows them', async () => {
  const { readFileSync } = await import('node:fs');
  const card = readFileSync('src/chat/LiveBuildCard.jsx', 'utf8'), list = readFileSync('src/chat/BuildTimeline.jsx', 'utf8');
  assert.doesNotMatch(list, /ResizeObserver|maxHeight/);
  assert.match(card, /<BuildTimeline rows=\{rows\} \/>/);      // not scroll: only an agent drawing one part beside it has a small list that scrolls
  assert.ok(card.indexOf('<BuildTimeline rows={rows} />') < card.indexOf('chat-live-now is-status'), 'the changing status line is under the steps');
});
