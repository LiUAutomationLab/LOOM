// The code view's own layers (line numbers, pinned headers) stay inside it: the ... menu opened under the pinned lines (2026-12-13).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const css = readFileSync(new URL('./src/styles.css', import.meta.url), 'utf8');

test('the code editor keeps its layers to itself, except while a suggestion box is open', () => {
  assert.match(css, /\.code-editor:not\(:has\(> \.cm-editor > \.cm-tooltip\)\) \{ isolation:isolate; \}/);
});
