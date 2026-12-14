// The Conversations list layout and sharing a conversation as Markdown or a page.
import test from 'node:test';
import assert from 'node:assert/strict';
import { groupThreads } from './src/chat/threads.js';
import { chatMarkdown, chatPage, fileNameFor } from './src/chat/exportChat.js';

test('pinned first, then groups by name, then the rest as Recent', () => {
  const groups = groupThreads([
    { thread_id: 'a', title: 'A' }, { thread_id: 'b', title: 'B', folder: 'Wheels' }, { thread_id: 'c', title: 'C', pinned: true, folder: 'Wheels' },
    { thread_id: 'd', title: 'D', folder: 'Brakes' }]);
  assert.deepEqual(groups.map(group => [group.label, group.items.map(item => item.thread_id)]),
    [['Pinned', ['c']], ['Brakes', ['d']], ['Wheels', ['b']], ['Recent', ['a']]]);
});

test('a plain list has no headings', () => {
  assert.deepEqual(groupThreads([{ thread_id: 'a' }, { thread_id: 'b' }]).map(group => group.label), ['']);
  assert.deepEqual(groupThreads([]), []);
});

const turns = [{ question: 'How heavy is it?', reply: 'It weighs **3.70 kg**.', steps: [{ label: 'Measure the model' }], seconds: 45.3, pictures: ['data:image/png;base64,AAAA'] },
  { question: 'Remember that the board is walnut', reply: 'Noted.', remembered: 'the board is walnut' }];

test('Markdown holds every question, answer, picture and the tools used', () => {
  const text = chatMarkdown({ title: 'Chess weight', model: 'ChessSet', turns, date: new Date(Date.UTC(2026, 11, 6, 18, 0)) });
  assert.match(text, /^# Chess weight\n\nMT Studio chat about ChessSet/);
  assert.match(text, /## 1\. How heavy is it\?\n\n!\[Attached picture 1\]\(data:image\/png;base64,AAAA\)\n\nIt weighs \*\*3\.70 kg\*\*\./);
  assert.match(text, /\*Used: Measure the model · 45\.3 s\*/);
  assert.match(text, /\*Saved to memory: the board is walnut\*/);
});

test('the page escapes the questions, holds the pictures and uses the drawn answers when given', () => {
  const page = chatPage({ title: 'A <b> test', turns: [{ question: '1 < 2 & "x"', reply: 'first\n\nsecond' }, ...turns], render: (text, index) => index === 2 ? '<p>drawn</p>' : undefined });
  assert.match(page, /<title>A &lt;b&gt; test<\/title>/);
  assert.match(page, /<p>1 &lt; 2 &amp; &quot;x&quot;<\/p>/);
  assert.match(page, /<p>first<\/p>\n<p>second<\/p>/);
  assert.match(page, /<img src="data:image\/png;base64,AAAA"/);
  assert.match(page, /<article><p>drawn<\/p><\/article>/);
  assert.doesNotMatch(page, /undefined/);
});

test('file names are safe', () => {
  assert.equal(fileNameFor('What: is "this"?', 'md'), 'What is this.md');
  assert.equal(fileNameFor('', 'html'), 'conversation.html');
});
