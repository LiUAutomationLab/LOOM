// /part, /assembly and /document (src/chat/newFlows.js, request item 29): each opens the app's own flow with the words filled in and
// makes nothing; the menu and /help list them.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { camelName, openNewDocument, openNewFile, takeNewDocument, withSummary } from './src/chat/newFlows.js';
import { helpCard, slashMenu, SLASH_HELP } from './src/chat/slashCommands.js';
import { STARTERS } from './src/newFileStarters.js';

const NAMES = ['part', 'assembly', 'document'];
const COMMANDS = ['help', 'param', 'undo', ...NAMES].map(name => ({ name, label: name }));
const recorder = () => { const fired = []; return { fired, fire: (name, detail) => fired.push({ name, detail }) }; };
const noWrites = run => {   // the flows only open: no request goes to the Studio
  const before = globalThis.fetch; let asked = 0;
  globalThis.fetch = () => { asked += 1; throw new Error('no request expected'); };
  try { return run(); } finally { globalThis.fetch = before; assert.equal(asked, 0); }
};

test('the three commands are in the / menu with an optional description, and in /help', () => {
  for (const name of NAMES) {
    assert.equal(SLASH_HELP[name].hint, '[description]');
    assert.ok(SLASH_HELP[name].example.startsWith(`/${name} `));
    assert.ok(!SLASH_HELP[name].needsArgs && !SLASH_HELP[name].server, name);
    assert.match(SLASH_HELP[name].about, /nothing is (made|written) until/);
  }
  assert.deepEqual(slashMenu('/pa', { commands: COMMANDS }).items.map(row => row.name), ['param', 'part']);
  assert.deepEqual(slashMenu('/as', { commands: COMMANDS }).items.map(row => row.name), ['assembly']);
  const args = slashMenu('/document wing', { commands: COMMANDS });
  assert.equal(args.mode, 'args'); assert.equal(args.hint, '[description]');
  const rows = helpCard(COMMANDS).rows.map(row => row[0]);
  for (const name of NAMES) assert.ok(rows.includes(`/${name} [description]`), name);
});

test('a file name is made from the words', () => {
  assert.equal(camelName('a light bracket for a 20 mm tube'), 'LightBracketFor20MmTube');
  assert.equal(camelName('  2 wheeled   trolley! '), 'WheeledTrolley');
  assert.equal(camelName('Flügel-Rippe'), 'FlugelRippe');
  assert.equal(camelName(''), '');
  assert.equal(camelName('42 7'), '');
  assert.ok(camelName('word '.repeat(30)).length <= 40);
  assert.match(camelName('one two three'), /^[A-Za-z]\w*$/);
});

test('the words become the starter\'s summary, quotes escaped, the rest of the source kept', () => {
  const part = STARTERS.find(row => row.id === 'part').source;
  const out = withSummary(part, 'a bracket with "two" holes');
  assert.match(out, /summary "A bracket with \\"two\\" holes\.";/);
  assert.equal(out.replace(/summary "(?:[^"\\]|\\.)*"/, ''), part.replace(/summary "(?:[^"\\]|\\.)*"/, ''));
  assert.equal(withSummary(part, '  '), part);
  assert.match(withSummary(STARTERS.find(row => row.id === 'assembly').source, 'a folding table'), /summary "A folding table\.";/);
});

test('/part and /assembly open New MT file on their tile with the name and summary, and make nothing', () => {
  for (const kind of ['part', 'assembly']) {
    const { fired, fire } = recorder();
    const card = noWrites(() => openNewFile(kind, 'a bracket with two M6 holes', fire));
    assert.deepEqual(fired, [{ name: 'mt-new-file', detail: { starter: kind, name: 'BracketWithTwoM6Holes', summary: 'a bracket with two M6 holes' } }]);
    assert.ok(card.ok); assert.equal(card.command, kind);
    assert.match(card.lines.join(' '), /BracketWithTwoM6Holes\.mt/); assert.match(card.lines.join(' '), /Nothing is made until/);
  }
  const { fired, fire } = recorder();
  const card = openNewFile('part', '', fire);   // no words: just the dialog, the name the server suggests
  assert.deepEqual(fired[0].detail, { starter: 'part', name: '', summary: '' });
  assert.match(card.lines[0], /Choose a name/);
});

test('/document opens New document in Documents with the name, and writes nothing', () => {
  const { fired, fire } = recorder();
  const card = noWrites(() => openNewDocument('wing spar specification', { sourcePath: 'User Library/Wing/Wing.mt', project: 'Wing' }, fire));
  assert.deepEqual(fired.map(row => row.name), ['mt-workspace-change', 'mt-docs']);
  assert.deepEqual(fired[0].detail, { space: 'documents' });
  assert.equal(fired[1].detail.page, 'library'); assert.equal(fired[1].detail.command, 'new');
  assert.ok(card.ok); assert.match(card.lines.join(' '), /User Library\/Wing\/Documents/); assert.match(card.lines.join(' '), /Nothing is written until/);
  const pending = takeNewDocument();
  assert.equal(pending.name, 'WingSparSpecification'); assert.equal(pending.description, 'wing spar specification');
  assert.equal(takeNewDocument(), null);   // read once
  openNewDocument('old words', { sourcePath: 'User Library/Wing/Wing.mt', project: 'Wing' }, () => {});
  assert.equal(takeNewDocument(Date.now() + 120000), null);   // a request nobody showed for a minute is dropped
});

test('/document with no model open, or one outside a project, says so and opens nothing', () => {
  const { fired, fire } = recorder();
  const none = openNewDocument('spec', {}, fire);
  assert.equal(none.ok, false); assert.match(none.title, /Open a model first/);
  const outside = openNewDocument('spec', { sourcePath: 'Library/Foo.mt', project: '' }, fire);
  assert.equal(outside.ok, false); assert.match(outside.title, /User Library project/);
  assert.deepEqual(fired, []); assert.equal(takeNewDocument(), null);
});

test('the panel, the dialog and the Documents form are wired to these flows', () => {
  const chat = readFileSync('src/ChatPanel.jsx', 'utf8'), app = readFileSync('src/App.jsx', 'utf8'), docs = readFileSync('src/documents/DocumentsWorkspace.jsx', 'utf8');
  assert.match(chat, /name: 'part',[^\n]*openNewFile\('part', args\)/);
  assert.match(chat, /name: 'assembly',[^\n]*openNewFile\('assembly', args\)/);
  assert.match(chat, /name: 'document',[^\n]*openNewDocument\(args, \{ sourcePath, project: fileProject \}\)/);
  const listener = app.slice(app.indexOf("const onNew = event"), app.indexOf("window.addEventListener('mt-new-file', onNew)"));
  assert.ok(listener.includes('setCreateOpen(true)') && listener.includes('withSummary(starter.source, summary)'));
  assert.ok(!/api\(|create\(/.test(listener), 'the listener only opens the dialog');
  const take = docs.slice(docs.indexOf('const takeAsked'), docs.indexOf('useEffect(takeAsked'));
  assert.ok(take.includes('takeNewDocument()') && take.includes("'mt-docs-new'"), 'the one New document window opens (DOC-068)');
  assert.ok(!/api\(|create\(/.test(take), 'the form is only filled in');
});
