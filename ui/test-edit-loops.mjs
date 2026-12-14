// AS-022 live check (2026-12-09): moving an exploded step down wrote only one of its two renumbering edits, leaving two steps 2.
// tools.run posts the draft as the window last drew it, so edits run one after another in a loop each start from the old text and
// only the last lands, unless each is given the text the one before made (`from`). Explode Play had the same loop.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const files = dir => readdirSync(dir).flatMap(name => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? files(path) : /\.(jsx?|mjs)$/.test(name) ? [path] : [];
});

test('no edit loop posts several commands without chaining them with from', () => {
  const loose = [];
  for (const path of files(new URL('./src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'))) {
    const text = readFileSync(path, 'utf8');
    for (const match of text.matchAll(/for \((?:const|let) [^)]*\)[^\n]*await [\w.?]+\.run\('module\.\w+'[^\n]*/g)) {
      if (!/\bfrom\b/.test(match[0])) loose.push(`${path}: ${match[0].trim().slice(0, 120)}`);
    }
  }
  assert.deepEqual(loose, []);
});

test('the explode step list and Play chain their edits', () => {
  const dialogs = readFileSync(new URL('./src/p6/P6Dialogs.jsx', import.meta.url), 'utf8');
  assert.match(dialogs, /async function editInTurn\(edits, group\)/);
  assert.match(dialogs, /\.\.\.\(from !== undefined \? \{ from \} : \{\}\)/);
  assert.match(dialogs, /await editInTurn\(edits, group\)/);
  assert.match(dialogs, /await editInTurn\(Object\.entries\(frame\), group\)/);
});
