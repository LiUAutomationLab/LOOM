import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

// Audit SK-002 (2026-12-08): `.sk-prompt input { width: 100% }` also stretched the Reference only / Doubled tick boxes into large empty squares.
// Guard for the class of bug: a rule that makes a bare `input` full width must leave tick boxes and radio buttons alone.
function cssFiles(dir) {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry => entry.isDirectory() ? cssFiles(join(dir, entry.name)) : entry.name.endsWith('.css') ? [join(dir, entry.name)] : []);
}
test('no full-width rule on a bare input catches tick boxes', () => {
  const bad = [];
  for (const file of cssFiles(new URL('./src', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'))) {
    const text = readFileSync(file, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
    for (const [, selector, body] of text.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      if (!/(?<![-\w])width:\s*100%/.test(body)) continue;
      for (const part of selector.split(',')) if (/(^|[\s>])input\s*$/.test(part)) bad.push(`${file}: ${part.trim()}`);
    }
  }
  assert.deepEqual(bad, [], 'use input:where(:not([type="checkbox"], [type="radio"])) for full-width text inputs');
});
