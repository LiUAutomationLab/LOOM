// The live build card's list of what an agent thought and did (chat/buildTimeline.js, 2026-12-13: a build with OpenCode showed no thinking and no tool calls)
import assert from 'node:assert/strict';
import test from 'node:test';
import { nowOf, targetOf, timelineOf } from './src/chat/buildTimeline.js';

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
