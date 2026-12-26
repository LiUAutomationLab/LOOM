// About > Licence lists every package the app installs (src/licences.js), so a new one is not forgotten there
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { OWN, OWN_NAME, PARTS } from './src/licences.js';
import { readSource } from './testSource.mjs';

const read = path => readSource(new URL(path, import.meta.url), 'utf8');
const listed = new Set(PARTS.flatMap(([, , rows]) => rows.flatMap(row => row[3])));
test('every Python package, needed or optional, has a licence line', () => {
  const names = [...read('../requirements.txt').matchAll(/^(?:# optional: )?([A-Za-z0-9_.-]+)(?:==|>=)/gm)].map(match => match[1]);
  assert.ok(names.length > 10);
  assert.deepEqual(names.filter(name => !listed.has(name)), []);
});
test('every package built into the interface has one', () => {
  assert.deepEqual(Object.keys(JSON.parse(read('./package.json')).dependencies).filter(name => !listed.has(name)), []);
});
test('About > About names the same licence as the Licence tab', () => {
  assert.match(OWN_NAME, /licen[cs]e/i);
  assert.ok(OWN.startsWith(`${OWN_NAME}. `));
  assert.match(read('./src/AboutDialog.jsx'), /<dt>Licence<\/dt><dd>\{OWN_NAME\}\./);
});
test('About has a Licence tab that says what LOOM itself allows', () => {
  assert.match(read('./src/AboutDialog.jsx'), /\['licence', 'Licence'\]/);
  assert.match(OWN, /Apache License 2\.0/);
  assert.match(read('../LICENSE'), /Apache License\s+Version 2\.0/);
});
test('the outside programs it tells people to install are listed (PG-032)', () => {
  const install = read('../mtstudio/harness/claude_acp.py').match(/INSTALL = '[^']*?(@[\w/-]+)'/)[1];
  assert.ok(listed.has(install), install);
  for (const name of ['libredwg', 'opencode', 'langchain-anthropic']) assert.ok(listed.has(name), name);
});
