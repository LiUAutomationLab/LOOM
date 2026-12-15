// /checkpoint, /compact and /recap in the Chat (src/chat/slashCommands.js, ChatPanel, SlashCard; server: mtstudio/studio/chat/slash.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { answeredByStudio, checkpointRetry, helpCard, recapCards, SERVER_COMMANDS, SLASH_HELP } from './src/chat/slashCommands.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');

test('the three are Studio commands with help rows', () => {
  for (const name of ['checkpoint', 'compact', 'recap']) {
    assert.ok(SERVER_COMMANDS.includes(name), name);
    assert.ok(answeredByStudio(name, 'words'), name);
    assert.ok(SLASH_HELP[name].example.startsWith(`/${name}`), name);
    assert.ok(!SLASH_HELP[name].noFile, `${name} belongs to the open file's conversation`);
  }
  const card = helpCard(['checkpoint', 'compact', 'recap'].map(name => ({ name, label: name })));
  assert.deepEqual(card.rows.map(row => row[0]), ['/checkpoint [message]', '/compact [turns to keep | undo]', '/recap']);
  assert.match(SLASH_HELP.compact.about, /every turn stays here/);
});

test('/recap sends the window\'s own cards, not the pending ones', () => {
  const turns = [{ question: 'How heavy?', reply: 'About 1 kg' }, { question: '/param width 80 mm', slash: { command: 'param', title: 'width 60 mm -> 80 mm', ok: true }, applied: 'yes' },
    { question: '/measure', slash: { command: 'measure', title: 'Working…', pending: true } }, { question: '/check x', slash: { command: 'check', title: 'No such check', ok: false } }];
  assert.deepEqual(recapCards(turns), [{ command: 'param', title: 'width 60 mm -> 80 mm', ok: true, applied: true }, { command: 'check', title: 'No such check', ok: false, applied: false }]);
  assert.deepEqual(recapCards(), []);
});

test('Save, then checkpoint asks again while the save is on its way, a dozen times at most', () => {
  assert.equal(checkpointRetry({ unsaved: true }, 1), true);
  assert.equal(checkpointRetry({ unsaved: true }, 12), false);
  assert.equal(checkpointRetry({ ok: true, version: 'abc1234' }, 1), false);
});

test('the panel offers them in the / menu and sends the conversation; the card has its buttons', () => {
  const panel = read('./src/ChatPanel.jsx');
  for (const name of ['checkpoint', 'compact', 'recap']) assert.match(panel, new RegExp(`\\{ name: '${name}', label: '[^']+', icon: \\w+, local: true, server: true \\}`), name);
  assert.match(panel, /if \(\['checkpoint', 'compact', 'recap'\]\.includes\(command\.name\)\) Object\.assign\(extra, \{ thread_id: threadId \|\| undefined, \.\.\.\(command\.name === 'recap' \? \{ cards: recapCards\(turns\) \} : \{\}\), \.\.\.more \}\)/);
  assert.match(panel, /if \(action\.save\) window\.dispatchEvent\(new Event\('mt-save'\)\)/);   // Save first: the editor's own save, never a silent one
  assert.match(panel, /onAction=\{pending \? undefined : action => slashAction\(turn, action\)\}/);
  const card = read('./src/chat/SlashCard.jsx');
  assert.match(card, /card\.actions\?\.length > 0 && onAction && /);
  assert.match(card, /onClick=\{\(\) => onAction\(action\)\}/);
});
