// About > Licence lists every package the app installs (src/licences.js), so a new one is not forgotten there
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { OWN, PARTS } from './src/licences.js';

const read = path => readFileSync(new URL(path, import.meta.url), 'utf8');
const listed = new Set(PARTS.flatMap(([, , rows]) => rows.flatMap(row => row[3])));
test('every Python package, needed or optional, has a licence line', () => {
  const names = [...read('../requirements.txt').matchAll(/^(?:# optional: )?([A-Za-z0-9_.-]+)(?:==|>=)/gm)].map(match => match[1]);
  assert.ok(names.length > 10);
  assert.deepEqual(names.filter(name => !listed.has(name)), []);
});
test('every package built into the interface has one', () => {
  assert.deepEqual(Object.keys(JSON.parse(read('./package.json')).dependencies).filter(name => !listed.has(name)), []);
});
test('About has a Licence tab that says what LOOM itself allows', () => {
  assert.match(read('./src/AboutDialog.jsx'), /\['licence', 'Licence'\]/);
  assert.match(OWN, /Private licence, all rights reserved/);
  assert.match(read('../LICENSE'), /private licence, all rights reserved/);
});
