// The quiet line where a long thread was cut for the model (src/chat/threadCut.js, ChatPanel).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { CUT_TEXT, summaryCut } from './src/chat/threadCut.js';

const plain = n => Array.from({ length: n }, (_, i) => ({ question: `q${i}`, reply: `a${i}` }));

test('a short thread has no cut', () => {
  assert.equal(summaryCut(plain(5)), null);
  assert.equal(summaryCut([]), null);
  assert.equal(summaryCut(undefined), null);
});

test('the line sits above the first turn kept word for word', () => {
  const turns = [...plain(10), { question: 'q10', reply: 'a10', shortened: { summarised: 6, kept: 4 } }];
  assert.deepEqual(summaryCut(turns), { index: 6, count: 6 });
  assert.equal(CUT_TEXT(6), 'Earlier turns are summarised for the model (6 turns)');
  assert.equal(CUT_TEXT(1), 'Earlier turns are summarised for the model (1 turn)');
});

test('the newest cut wins and slash turns are not counted', () => {
  const turns = [...plain(8), { question: 'q8', shortened: { summarised: 4, kept: 4 } }, { question: '/check', slash: {} }, { question: 'q9', shortened: { summarised: 5, kept: 4 } }];
  assert.deepEqual(summaryCut(turns), { index: 5, count: 5 });
});

test('the Chat panel draws the line once, quietly, from summaryCut', () => {
  const panel = readFileSync(new URL('./src/ChatPanel.jsx', import.meta.url), 'utf8');
  assert.match(panel, /import \{ CUT_TEXT, summaryCut \} from '\.\/chat\/threadCut\.js'/);
  assert.match(panel, /const cut = summaryCut\(turns\)/);
  assert.match(panel, /cut\?\.index === index && <p className="mtc-cut mtc-dim"[^>]*>\{CUT_TEXT\(cut\.count\)\}<\/p>/);
  assert.match(readFileSync(new URL('./src/chat/chatPanel.css', import.meta.url), 'utf8'), /\.mtc-cut \{/);
});
