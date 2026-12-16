import assert from 'node:assert/strict';
import test from 'node:test';
import { fileTitle, fileUrl, localLink, pathBeside, picturesBeside, placeFiles, readable } from './src/libraryFiles.js';
import { parseBlocks } from './src/chat/chatMarkdown.js';

const row = (path, kind = 'picture') => ({ path, name: path.split('/').pop(), kind });
const PEN = [row('User Library/Pen/README.md', 'text'), row('User Library/Pen/Docs/Notes.md', 'text'), row('User Library/Pen/Pictures/a.jpg'), row('User Library/Pen/Pictures/b.png'), row('User Library/Cup/c.jpg')];

test('each file stands in its folder of the tree, and the models are left alone', () => {
  const root = { children: { 'User Library': { children: { Pen: { children: {}, entries: ['Pen.mt'] } }, entries: [] } }, entries: [] };
  placeFiles(root, PEN);
  const pen = root.children['User Library'].children.Pen;
  assert.deepEqual(pen.entries, ['Pen.mt']); assert.deepEqual(pen.files.map(file => file.name), ['README.md']);
  assert.deepEqual(pen.children.Pictures.files.map(file => file.name), ['a.jpg', 'b.png']);
  assert.equal(pen.children.Pictures.folderPath, 'User Library/Pen/Pictures');
});

test('a search keeps the files it names, by file or folder', () => {
  const found = needle => { const root = { children: {}, entries: [] }; placeFiles(root, PEN, needle); return Object.keys(root.children['User Library']?.children || {}); };
  assert.deepEqual(found('notes'), ['Pen']); assert.deepEqual(found('cup'), ['Cup']); assert.deepEqual(found('user library'), []);
});

test('a list without files, kept from before, is fine', () => { assert.deepEqual(placeFiles({ children: {} }, undefined), { children: {} }); });

test('next and previous go through the pictures of one folder', () => {
  assert.deepEqual(picturesBeside(PEN[2], PEN).map(file => file.name), ['a.jpg', 'b.png']);
  assert.deepEqual(picturesBeside(PEN[0], PEN), []);
});

test('an address in a document is found from where the document stands, and never outside a project', () => {
  const from = 'User Library/Pen/Docs/Notes.md';
  assert.equal(pathBeside(from, '../Pictures/a.jpg'), 'User Library/Pen/Pictures/a.jpg');
  assert.equal(pathBeside(from, '<my%20file.md#top>'), 'User Library/Pen/Docs/my file.md');
  for (const out of ['../../../../secret.md', 'https://example.com/a.jpg', 'javascript:alert(1)', '/etc/a.md', '#top', '', '../../../x.md']) assert.equal(pathBeside(from, out), null, out);
});

test('links and pictures of a document become addresses the window knows; a web picture is only a link', () => {
  const from = 'User Library/Pen/README.md', links = text => { const out = []; const walk = parts => parts.forEach(part => { if (part.t === 'link') out.push(part.href); if (part.children) walk(part.children); });
    for (const block of parseBlocks(readable(text, from))) (block.rows ? [...block.head, ...block.rows.flat()] : block.lines || block.items || [block.inlines || []]).forEach(walk); return out; };
  assert.deepEqual(links('See ![](Pictures/a.jpg) and [the notes](Docs/Notes.md).').map(localLink), [{ kind: 'picture', path: 'User Library/Pen/Pictures/a.jpg' }, { kind: 'file', path: 'User Library/Pen/Docs/Notes.md' }]);
  assert.deepEqual(links('| A |\n|---|\n| ![](Pictures/a.jpg)<br>Caption |').map(localLink), [{ kind: 'picture', path: 'User Library/Pen/Pictures/a.jpg' }]);
  assert.deepEqual(links('![far](https://example.com/x.png)'), ['https://example.com/x.png']);
  assert.equal(localLink('https://example.com/x.png'), null);
  assert.deepEqual(links('[odd](<Docs/a (1).md>)').map(localLink), [{ kind: 'file', path: 'User Library/Pen/Docs/a (1).md' }]);
  assert.equal(readable('```\n![](Pictures/a.jpg)<br>\n```', from), '```\n![](Pictures/a.jpg)<br>\n```');
});

test('a paragraph written over several lines is one paragraph; lists, tables, headings and code keep their lines', () => {
  const from = 'User Library/Pen/README.md';
  assert.equal(readable('One\r\ntwo\nthree\n\nFour  \nfive', from), 'One two three\n\nFour  \nfive');
  const kept = '# Head\nText\n- a\n- b\n1. c\n> q\n| A | B |\n|---|---|\n| 1 | 2 |\n```\nx\ny\n```\nz';
  assert.equal(readable(kept, from), kept);
  assert.equal(readable('- a long\n  point\n- b', from), '- a long\n  point\n- b');
});

test('names and addresses', () => {
  assert.equal(fileTitle(PEN[2]), 'a'); assert.equal(fileUrl('User Library/P&Q/a b.jpg'), '/api/library/file?path=User%20Library%2FP%26Q%2Fa%20b.jpg');
});
