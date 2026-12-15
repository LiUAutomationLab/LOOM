import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';

test('no test opens the Studio a person works in unless it is named', () => {
  const bad = readdirSync('.').filter(name => /^test-.*\.mjs$/.test(name) && /\|\|\s*['"`]http:\/\/(?:127\.0\.0\.1|localhost):3031/.test(readFileSync(name, 'utf8')));
  assert.deepEqual(bad, []);
});
