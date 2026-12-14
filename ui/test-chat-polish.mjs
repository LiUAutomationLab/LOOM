// Chat polish from the 2026-12-08 critique: tool errors in plain words, the change card not repeating the answer, MT code labelled
// "text" still coloured, and a line under each conversation's name in History.
import assert from 'node:assert/strict';
import test from 'node:test';
import { plainToolError } from './src/chat/toolErrors.js';
import { saidAbove } from './src/chat/proposalText.js';
import { looksLikeMt } from './src/chat/chatMarkdown.js';
import { historyLine } from './src/chat/threads.js';

test('a tool error names the tool and says what happened in plain words', () => {
  assert.equal(plainToolError('Measure the model', 'Skill arguments are outside the allowed contract'), 'Measure the model: the model gave it an input it does not take.');
  assert.equal(plainToolError('Open a page', 'Per-message skill limit reached'), 'Open a page: not run: this answer had already used all its tool calls.');
  assert.equal(plainToolError('Open a page', "No page 'class:Rook'."), "Open a page failed: No page 'class:Rook'.");
});

test('the change card does not repeat the sentence the answer opened with', () => {
  const summary = 'Sealing the bore means filling the 12 mm hole with a solid plug that spans the full 20 mm height.';
  assert.equal(saidAbove(`${summary} I'll add a cylinder on the axis.`, summary), true);
  assert.equal(saidAbove('I added a plug.', summary), false);
  assert.equal(saidAbove('Fill it.', 'Fill it'), false);   // too short to judge: the card keeps its own words
});

test('MT written under "text" is recognised as MT, other text is not', () => {
  assert.equal(looksLikeMt('text', 'bore: HoleSolid(solid=disc.solid, x=0 mm, diameter=25 mm)'), true);
  assert.equal(looksLikeMt('', 'parameter width = 20 mm'), true);
  assert.equal(looksLikeMt('python', 'bore: HoleSolid(solid=disc.solid, x=0 mm)'), false);   // a named language is left alone
  assert.equal(looksLikeMt('text', 'Mass: 0.255 kg\nVolume: 32.5 cm3'), false);
});

test('a conversation in History says how long it is and when it was last used', () => {
  const now = Date.parse('2026-12-08T10:00:00Z');
  assert.equal(historyLine({ turns: 3, updated_at: '2026-12-08 08:00:00' }, now), '3 turns · 2 h ago');
  assert.equal(historyLine({ turns: 1, updated_at: '2026-12-07 09:00:00' }, now), '1 turn · yesterday');
  assert.equal(historyLine({ turns: 0 }, now), '');
});
