import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

// Hands-on pass 32: the Parameters dialog's Graph tab drew pale text on pale boxes in the dark theme, because p6.css read theme variables the app never
// defines (--surface-1, --surface-2) and fell back to light colours. It now uses the app's own tokens; the Table tab's wide table scrolls in its box.
const css = readFileSync(new URL('./src/p6/p6.css', import.meta.url), 'utf8'), styles = readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');
test('p6.css uses only theme variables the app defines', () => {
  const used = [...css.matchAll(/var\((--[a-z0-9-]+)/g)].map(match => match[1]);
  const undefinedOnes = [...new Set(used)].filter(name => !styles.includes(`${name}:`));
  assert.deepEqual(undefinedOnes.filter(name => /surface/.test(name)), []);
  assert.match(css, /\.p6-graph text \{[^}]*var\(--sc-text/);
});
test('the table tab scrolls inside its own box', () => {
  assert.match(css, /\.p6-table-wrap \{[^}]*overflow-x: auto/);
});
