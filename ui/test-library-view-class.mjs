import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = name => readFileSync(new URL(name, import.meta.url), 'utf8');

test('no rule of the Library styles the model workspace, whose own class is library-view', () => {
  assert.doesNotMatch(read('./src/styles.css'), /^\.library-view button/m);
});
