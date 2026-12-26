// Read-only MT code (MtCode.jsx) has a size of its own: it took the browser's 16px pre font where a panel set none, so the code of a
// part being built in an assembly read much larger than the Code view. Run: node test-mt-code-size.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('every MtCode block has a default size that any panel can override', () => {
  assert.match(readFileSync('src/styles.css', 'utf8'), /:where\(\.mt-code\) \{ font-size:var\(--code-size-small\); line-height:1\.55; \}/);
});

test('the code of a part in a live assembly build reads like the Code view, with line numbers', () => {
  assert.match(readFileSync('src/LibraryWorkspace.jsx', 'utf8'), /<MtCode text=\{drawn\.source\} firstLine=\{1\} className="live-part-source"/);
  assert.match(readFileSync('src/chat/chatPanel.css', 'utf8'), /\.live-part-code \.live-part-source \{[^}]*font-size: var\(--code-size\); line-height: var\(--code-line\);/);
});
