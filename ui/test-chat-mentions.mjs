// @ mentions in the Chat box (src/chat/mentions.js): what the menu offers, filtering, inserting the label, the keys, and what a message carries.
import test from 'node:test';
import assert from 'node:assert/strict';
import { filterMentions, insertMention, mentionAt, mentionKey, mentionMenu, mentionRows, mentionsIn } from './src/chat/mentions.js';

const SOURCE = `MT Block {
  parameters {
    parameter Length sizeX domain [10 mm, 500 mm] default 80 mm;
    parameter Length wall default 3 mm;
  }
  steps {
    module Geometry.Solids.Box block;
    block.sizeX = inputs.sizeX;
    module Geometry.Solids.Cylinder bore;
  }
}`;
const MODELS = [{ id: 'User Library/P/Block.mt', label: 'Block' }, { id: 'User Library/P/Bracket.mt', label: 'Bracket' }, { id: 'User Library/P/library/Wall.mt', label: 'Wall' }];
const PICK = { kind: 'edge', owner: 'block', selector: 'block.solid[top,front]', words: ['top', 'front'], meaning: 'top face; front face', point_mm: [10, 0, 20] };
const rows = mentionRows({ source: SOURCE, models: MODELS, picks: [PICK, PICK, null], sourcePath: 'User Library/P/Block.mt' });

test('the menu offers parameters, modules, picks and the other models, with unique labels', () => {
  assert.deepEqual(rows.map(row => `${row.kind}:${row.label}`),
    ['parameter:sizeX', 'parameter:wall', 'module:block', 'module:bore', 'edge:block.edge', 'model:Bracket', 'model:Wall.model']);
  assert.equal(rows.find(row => row.label === 'sizeX').detail, 'parameter, now 80 mm');
  assert.equal(rows.find(row => row.label === 'block').detail, 'module Box');
  assert.equal(rows.find(row => row.kind === 'edge').id, 'block.solid[top,front]');
  assert.ok(!rows.some(row => row.id === 'User Library/P/Block.mt'), 'the open model is not offered');
  assert.deepEqual(mentionRows(), []);
});

test('an @ being typed is found at the caret, not inside a word or an address', () => {
  assert.deepEqual(mentionAt('make @si'), { start: 5, query: 'si' });
  assert.deepEqual(mentionAt('@'), { start: 0, query: '' });
  assert.deepEqual(mentionAt('make @si bigger', 8), { start: 5, query: 'si' });
  assert.equal(mentionAt('mail me@home'), null);
  assert.equal(mentionAt('make @si bigger'), null);   // the caret is past the word
});

test('filtering puts the names that start with the query first', () => {
  assert.deepEqual(filterMentions(rows, 'b').map(row => row.label), ['block', 'bore', 'block.edge', 'Bracket']);
  assert.deepEqual(filterMentions(rows, 'all').map(row => row.label), ['wall', 'Wall.model']);
  assert.deepEqual(filterMentions(rows, 'box').map(row => row.label), ['block']);   // by its detail
  assert.equal(filterMentions(rows, '').length, 7);
  assert.equal(filterMentions(rows, '', 3).length, 3);
  assert.deepEqual(mentionMenu('hi @zz', 6, rows).items, []);
  assert.equal(mentionMenu('hello', 5, rows), null);
});

test('choosing a row puts @label in the box and the caret after it', () => {
  const sizeX = rows.find(row => row.label === 'sizeX');
  assert.deepEqual(insertMention('make @si', 8, sizeX), { text: 'make @sizeX ', caret: 12 });
  assert.deepEqual(insertMention('make @si bigger', 8, sizeX), { text: 'make @sizeX bigger', caret: 12 });
  assert.deepEqual(insertMention('@', 1, sizeX), { text: '@sizeX ', caret: 7 });
  assert.deepEqual(insertMention('no at here', 3, sizeX), { text: 'no at here', caret: 3 });
});

test('the keys move, choose and close the menu; other keys stay the box’s', () => {
  const menu = mentionMenu('@b', 2, rows);
  assert.deepEqual(mentionKey('ArrowDown', menu), { move: 1 });
  assert.deepEqual(mentionKey('ArrowUp', menu), { move: -1 });
  assert.deepEqual(mentionKey('Enter', menu, 2), { choose: 2 });
  assert.deepEqual(mentionKey('Tab', menu, 99), { choose: menu.items.length - 1 });
  assert.equal(mentionKey('Enter', menu, 0, { shift: true }), null);
  assert.deepEqual(mentionKey('Escape', menu), { hide: true });
  assert.equal(mentionKey('a', menu), null);
  assert.equal(mentionKey('Enter', null), null);
  assert.equal(mentionKey('Enter', mentionMenu('@zz', 3, rows)), null);   // nothing matches: Enter sends
});

test('a message carries each @label that names something, once; unknown @words stay text', () => {
  const carried = mentionsIn('Set @sizeX to twice @wall, round @block.edge and copy @Bracket. Also @sizeX, @nobody, me@home.', rows);
  assert.deepEqual(carried.map(row => [row.kind, row.id, row.label]), [
    ['parameter', 'sizeX', 'sizeX'], ['parameter', 'wall', 'wall'], ['edge', 'block.solid[top,front]', 'block.edge'], ['model', 'User Library/P/Bracket.mt', 'Bracket']]);
  assert.match(carried[2].detail, /block\.solid\[top,front\]; top face; front face; at 10, 0, 20 mm/);
  assert.equal(carried[0].detail, undefined);
  assert.deepEqual(mentionsIn('no mentions here', rows), []);
  assert.deepEqual(mentionsIn('@SIZEX please', rows).map(row => row.label), ['sizeX']);
});
