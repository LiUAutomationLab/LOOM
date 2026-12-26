// The Project memory page shows the project's PROJECT.md, edits it in a plain textarea and offers to create it (harness/project_file.py, 2026-12-09)
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { readSource } from './testSource.mjs';
const page = readSource(new URL('./src/agentic/ProjectPage.jsx', import.meta.url), 'utf8');
test('the Project page has a PROJECT.md section beside the standing instructions', () => {
  assert.match(page, /<ProjectFile project=\{project\}[\s\S]*<ProjectNotes project=\{project\}/);
  assert.match(page, /api\(`\/api\/harness\/project-file\?project=\$\{encodeURIComponent\(project\)\}`\)/);
});
test('saving posts only the project, the text and which version was edited, never a path', () => {
  assert.match(page, /api\('\/api\/harness\/project-file\/save', \{ method: 'POST', body: JSON\.stringify\(\{ project, text: draft, base: file\.hash \?\? '' \}\) \}\)/);
});
test('a missing file offers Create PROJECT.md, prefilled with the template, and a present one an Edit button', () => {
  assert.match(page, /onClick=\{\(\) => setDraft\(file\.template\)\}>Create PROJECT\.md</);
  assert.match(page, /onClick=\{\(\) => setDraft\(file\.text\)\}>Edit</);
  assert.match(page, /<textarea aria-label=\{`PROJECT\.md for \$\{project\}`\}/);
});
